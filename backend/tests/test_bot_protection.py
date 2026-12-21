"""Security & Bot Attack Protection Tests (rate limits, honeypot, tokens, spam, headers)."""

import os
import time
import pytest
from fastapi.testclient import TestClient
from pymongo import MongoClient

os.environ["DATABASE_NAME"] = "buts_tbms_test"

from app.core.bot_protection import create_form_token, rate_limiter  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def setup_test_db():
    os.environ["BOT_MIN_FORM_SECONDS"] = "1.5"
    get_settings.cache_clear()
    rate_limiter.reset()
    settings = get_settings()
    sync_client = MongoClient(settings.MONGODB_URL)
    db = sync_client[settings.DATABASE_NAME]
    for col in ("users", "site_settings", "site_inquiries"):
        db[col].delete_many({})
    db.users.insert_one(
        {
            "username": "sec_admin",
            "full_name": "Security Admin",
            "password_hash": hash_password("Secret123!"),
            "role": "admin",
            "is_active": True,
        }
    )
    yield
    rate_limiter.reset()
    sync_client.drop_database(settings.DATABASE_NAME)
    sync_client.close()


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _valid_token_aged(seconds_ago: float = 3.0) -> str:
    return create_form_token(issued_ms=int((time.time() - seconds_ago) * 1000))


def test_security_headers_and_scanner_ua_block(client: TestClient):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.headers["x-content-type-options"] == "nosniff"
    assert res.headers["x-frame-options"] == "DENY"
    assert res.headers["referrer-policy"] == "strict-origin-when-cross-origin"

    for scanner_ua in ("sqlmap/1.7.2", "Nikto/2.1.6", "masscan/1.3"):
        blocked = client.get(
            "/api/v1/website/public",
            headers={"User-Agent": scanner_ua},
        )
        assert blocked.status_code == 403


def test_honeypot_fast_submit_tampered_token_and_spam_blocked(client: TestClient):
    rate_limiter.reset()

    # 1. Missing token
    missing = client.post(
        "/api/v1/website/inquiries",
        json={
            "name": "Bot User",
            "phone": "+91 98000 11111",
            "from_location": "Mumbai",
            "to_location": "Delhi",
        },
    )
    assert missing.status_code == 400

    # 2. Tampered token
    tampered = client.post(
        "/api/v1/website/inquiries",
        json={
            "name": "Bot User",
            "phone": "+91 98000 11111",
            "from_location": "Mumbai",
            "to_location": "Delhi",
            "form_token": "1700000000000.abcdef.000000000000000000000000",
        },
    )
    assert tampered.status_code == 400

    # 3. Instant submission (< 1.5s) blocked
    rate_limiter.reset()
    fresh_token = client.get("/api/v1/website/public").json()["form_token"]
    too_fast = client.post(
        "/api/v1/website/inquiries",
        json={
            "name": "Fast Bot",
            "phone": "+91 98000 11112",
            "from_location": "Mumbai",
            "to_location": "Delhi",
            "form_token": fresh_token,
        },
    )
    assert too_fast.status_code == 400
    assert "too fast" in too_fast.json()["detail"].lower()

    # 4. Honeypot filled -> rejected
    rate_limiter.reset()
    honeypot_hit = client.post(
        "/api/v1/website/inquiries",
        json={
            "name": "Spam Bot",
            "phone": "+91 98000 11113",
            "from_location": "Mumbai",
            "to_location": "Delhi",
            "company_website": "https://spam-links.example",
            "form_token": _valid_token_aged(3.0),
        },
    )
    assert honeypot_hit.status_code == 400

    # 5. Script/URL spam inside message -> rejected
    rate_limiter.reset()
    spam_msg = client.post(
        "/api/v1/website/inquiries",
        json={
            "name": "SEO Spammer",
            "phone": "+91 98000 11114",
            "from_location": "Mumbai",
            "to_location": "Delhi",
            "message": "Check cheap deals at https://badsite.example <script>alert(1)</script>",
            "form_token": _valid_token_aged(3.0),
        },
    )
    assert spam_msg.status_code == 400


def test_inquiry_burst_duplicate_and_login_rate_limits(client: TestClient):
    rate_limiter.reset()

    base = {
        "name": "Legit Shipper",
        "phone": "+91 98222 33344",
        "from_location": "Bhiwandi",
        "to_location": "Ambala",
        "form_token": _valid_token_aged(4.0),
    }
    first = client.post("/api/v1/website/inquiries", json=base)
    assert first.status_code == 201

    # Duplicate route+phone within 15 mins blocked (429)
    dup = client.post(
        "/api/v1/website/inquiries",
        json={**base, "form_token": _valid_token_aged(4.0)},
    )
    assert dup.status_code == 429

    # 3rd submission in 60s hits middleware burst limit (429 + Retry-After)
    third = client.post(
        "/api/v1/website/inquiries",
        json={
            "name": "Third Attempt",
            "phone": "+91 98222 99999",
            "from_location": "Vapi",
            "to_location": "Jammu",
            "form_token": _valid_token_aged(4.0),
        },
    )
    assert third.status_code == 429
    assert int(third.headers["retry-after"]) >= 1

    # Auth brute-force limit (>25 attempts / 5m) + no-store header
    rate_limiter.reset()
    for _ in range(25):
        r = client.post(
            "/api/v1/auth/login",
            json={"username": "sec_admin", "password": "WrongPassword!"},
        )
        assert r.status_code == 401
        assert r.headers.get("cache-control") == "no-store"

    locked = client.post(
        "/api/v1/auth/login",
        json={"username": "sec_admin", "password": "WrongPassword!"},
    )
    assert locked.status_code == 429
    assert int(locked.headers["retry-after"]) >= 1
