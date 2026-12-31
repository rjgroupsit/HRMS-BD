"""Pydantic schemas for Authentication APIs."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.users.schemas.user import NormalizedEmail, RoleResponse


class LoginRequest(BaseModel):
    """Login request credentials."""

    email: NormalizedEmail
    password: str = Field(min_length=1)


class AuthUserResponse(BaseModel):
    """Authenticated user details returned in login and /me endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    role: RoleResponse
    is_active: bool
    last_login_at: datetime | None = None


class LoginResponse(BaseModel):
    """Login response containing JWT pair, user info, and role info."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: AuthUserResponse
    role: RoleResponse


class RefreshTokenRequest(BaseModel):
    """Refresh token rotation request."""

    refresh_token: str = Field(min_length=1)


class TokenPairResponse(BaseModel):
    """Rotated access and refresh token pair."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class LogoutRequest(BaseModel):
    """Logout request carrying the refresh token to revoke."""

    refresh_token: str = Field(min_length=1)


class CurrentUserResponse(BaseModel):
    """Authenticated current user profile retrieved from database."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    role: RoleResponse
    is_active: bool
