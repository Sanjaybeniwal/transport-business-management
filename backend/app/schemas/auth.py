"""Authentication and user schemas."""

from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field

UserRole = Literal["admin", "operations", "accounts", "viewer"]


class LoginRequest(BaseModel):
    """Credentials payload for JWT login."""

    username: str = Field(..., min_length=2, max_length=64)
    password: str = Field(..., min_length=4, max_length=128)


class RefreshRequest(BaseModel):
    """Refresh token payload."""

    refresh_token: str = Field(..., min_length=10)


class UserOut(BaseModel):
    """Public user representation (never includes password_hash)."""

    id: str
    username: str
    full_name: str
    email: Optional[str] = None
    role: UserRole
    is_active: bool
    created_at: Optional[datetime] = None


class TokenResponse(BaseModel):
    """JWT access and refresh token response."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut


class UserCreate(BaseModel):
    """Admin payload to create a new system user."""

    username: str = Field(..., min_length=2, max_length=64)
    full_name: str = Field(..., min_length=2, max_length=120)
    email: Optional[str] = None
    password: str = Field(..., min_length=6, max_length=128)
    role: UserRole = "viewer"


class UserUpdate(BaseModel):
    """Admin payload to update user role, status, or password."""

    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    email: Optional[str] = None
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None
    password: Optional[str] = Field(default=None, min_length=6, max_length=128)


def serialize_user(doc: dict) -> UserOut:
    """Convert a MongoDB user document into a UserOut schema."""
    return UserOut(
        id=str(doc["_id"]),
        username=doc["username"],
        full_name=doc.get("full_name", doc["username"]),
        email=doc.get("email"),
        role=doc.get("role", "viewer"),
        is_active=doc.get("is_active", True),
        created_at=doc.get("created_at"),
    )
