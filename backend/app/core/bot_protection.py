"""Bot attack protection: rate limiting, scanner blocking, HMAC form tokens & spam filtering."""

from collections import defaultdict, deque
import hashlib
import hmac
import re
import secrets
import time
from threading import Lock
from typing import Deque, Dict, Optional, Tuple
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from app.core.config import get_settings

BLOCKED_BOT_UA_RE = re.compile(
    r"(sqlmap|nikto|nessus|masscan|zgrab|dirbuster|gobuster|wpscan|nuclei|acunetix|hydra|havij|netsparker)",
    re.IGNORECASE,
)

SPAM_OR_SCRIPT_RE = re.compile(
    r"(https?://|www\.|<\s*script|<\s*/\s*script|javascript:|onerror\s*=|onload\s*=|<\s*iframe)",
    re.IGNORECASE,
)


class SlidingWindowLimiter:
    """Thread-safe in-memory per-key sliding-window rate limiter."""

    def __init__(self) -> None:
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()

    def check(self, key: str, max_requests: int, window_seconds: int) -> Tuple[bool, int]:
        """Record a hit and return (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= max_requests:
                retry_after = max(1, int(window_seconds - (now - q[0])) + 1)
                return False, retry_after
            q.append(now)
            return True, 0


rate_limiter = SlidingWindowLimiter()


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        first = forwarded.split(",", 1)[0].strip()
        if first:
            return first
    real_ip = request.headers.get("x-real-ip")
    if real_ip and real_ip.strip():
        return real_ip.strip()
    return request.client.host if request.client else "unknown"


def create_form_token(issued_ms: Optional[int] = None) -> str:
    """Generate a stateless HMAC-signed timestamp token for the public quote form."""
    settings = get_settings()
    ts_ms = issued_ms if issued_ms is not None else int(time.time() * 1000)
    nonce = secrets.token_hex(6)
    payload = f"{ts_ms}.{nonce}"
    sig = hmac.new(
        settings.JWT_SECRET_KEY.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()[:24]
    return f"{payload}.{sig}"


def verify_form_token(
    token: Optional[str],
    min_elapsed_seconds: Optional[float] = None,
    max_age_seconds: int = 14400,
) -> Tuple[bool, str]:
    """Validate form token signature, expiry, and minimum human fill time."""
    if not token or token.count(".") != 2:
        return False, "Invalid or missing security token. Please refresh the page and try again."
    ts_str, nonce, sig = token.split(".", 2)
    if not ts_str.isdigit() or not nonce:
        return False, "Malformed security token."
    settings = get_settings()
    payload = f"{ts_str}.{nonce}"
    expected_sig = hmac.new(
        settings.JWT_SECRET_KEY.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()[:24]
    if not hmac.compare_digest(sig, expected_sig):
        return False, "Security token verification failed. Please reload the page."

    now_ms = int(time.time() * 1000)
    elapsed_sec = (now_ms - int(ts_str)) / 1000.0
    min_sec = (
        settings.BOT_MIN_FORM_SECONDS
        if min_elapsed_seconds is None
        else min_elapsed_seconds
    )
    if elapsed_sec < min_sec:
        return False, "Submission was too fast. Please wait a moment and submit again."
    if elapsed_sec > max_age_seconds:
        return False, "Form session expired. Please refresh the page and submit again."
    return True, ""


def contains_spam_or_injection(*values: Optional[str]) -> bool:
    for val in values:
        if val and SPAM_OR_SCRIPT_RE.search(val):
            return True
    return False


class BotProtectionMiddleware(BaseHTTPMiddleware):
    """Apply UA scanner filtering, sliding-window rate limits, and defensive HTTP headers."""

    async def dispatch(self, request: Request, call_next):
        settings = get_settings()
        ua = request.headers.get("user-agent", "")
        if ua and BLOCKED_BOT_UA_RE.search(ua):
            return JSONResponse(
                status_code=403,
                content={"detail": "Automated security scanner blocked."},
            )

        if settings.BOT_RATE_LIMIT_ENABLED and request.method != "OPTIONS":
            ip = get_client_ip(request)
            path = request.url.path

            # Strict protection on public quote form submissions
            if path == "/api/v1/website/inquiries" and request.method == "POST":
                ok_burst, retry_b = rate_limiter.check(f"inq_burst:{ip}", 2, 60)
                if not ok_burst:
                    return JSONResponse(
                        status_code=429,
                        headers={"Retry-After": str(retry_b)},
                        content={
                            "detail": f"Too many quote requests. Please wait {retry_b}s before retrying."
                        },
                    )
                ok_win, retry_w = rate_limiter.check(f"inq_win:{ip}", 5, 600)
                if not ok_win:
                    return JSONResponse(
                        status_code=429,
                        headers={"Retry-After": str(retry_w)},
                        content={
                            "detail": "Rate limit exceeded for quote submissions. Please call dispatch directly or retry shortly."
                        },
                    )

            # Brute-force / credential stuffing protection on auth endpoints
            elif path in ("/api/v1/auth/login", "/api/v1/auth/refresh") and request.method == "POST":
                ok_auth, retry_a = rate_limiter.check(f"auth:{ip}", 25, 300)
                if not ok_auth:
                    return JSONResponse(
                        status_code=429,
                        headers={"Retry-After": str(retry_a)},
                        content={
                            "detail": f"Too many authentication attempts. Try again in {retry_a}s."
                        },
                    )

            # Global API anti-flood limiter
            elif path.startswith("/api/v1/"):
                ok_api, retry_g = rate_limiter.check(f"api:{ip}", 180, 60)
                if not ok_api:
                    return JSONResponse(
                        status_code=429,
                        headers={"Retry-After": str(retry_g)},
                        content={"detail": "Too many requests. Please slow down."},
                    )

        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )
        if request.url.path.startswith("/api/v1/auth/"):
            response.headers["Cache-Control"] = "no-store"
        return response
