"""Pydantic schemas for User and Role APIs."""

import re
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

_EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _normalize_and_validate_email(value: str) -> str:
    """Trim whitespace, lowercase, and validate basic email structure."""
    normalized = value.strip().lower()
    if not normalized or len(normalized) > 255 or not _EMAIL_REGEX.match(normalized):
        raise ValueError("Invalid email address format.")
    return normalized


def _validate_non_empty_name(value: str) -> str:
    """Trim whitespace and ensure name is non-empty."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Name cannot be blank.")
    return cleaned


def _validate_password_strength(value: str) -> str:
    """Enforce minimum length and bcrypt 72-byte upper bound."""
    if len(value) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if len(value.encode("utf-8")) > 72:
        raise ValueError("Password must not exceed 72 bytes.")
    return value


NormalizedEmail = Annotated[str, AfterValidator(_normalize_and_validate_email)]
CleanName = Annotated[str, Field(min_length=1, max_length=150), AfterValidator(_validate_non_empty_name)]
PasswordStr = Annotated[str, AfterValidator(_validate_password_strength)]


class RoleResponse(BaseModel):
    """Public representation of a system role."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    role_name: str
    description: str | None = None
    is_active: bool


class UserResponse(BaseModel):
    """Public user representation excluding password_hash."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    role_id: int
    role: RoleResponse
    is_active: bool
    last_login_at: datetime | None = None
    created_at: datetime
    updated_at: datetime | None = None
    created_by: int | None = None
    updated_by: int | None = None


class UserListResponse(BaseModel):
    """Paginated list of user accounts."""

    items: list[UserResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class UserCreateRequest(BaseModel):
    """Request payload for MD creating a new user."""

    name: CleanName
    email: NormalizedEmail
    password: PasswordStr
    confirm_password: str = Field(min_length=1)
    role_id: int = Field(gt=0)

    @model_validator(mode="after")
    def validate_password_match(self) -> "UserCreateRequest":
        if self.password != self.confirm_password:
            raise ValueError("Password and confirm_password do not match.")
        return self


class UserUpdateRequest(BaseModel):
    """Request payload for MD updating an existing user."""

    name: CleanName | None = None
    email: NormalizedEmail | None = None
    role_id: int | None = Field(default=None, gt=0)
    is_active: bool | None = None


class AdminChangePasswordRequest(BaseModel):
    """Request payload for MD changing another user's password."""

    new_password: PasswordStr
    confirm_password: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_password_match(self) -> "AdminChangePasswordRequest":
        if self.new_password != self.confirm_password:
            raise ValueError("new_password and confirm_password do not match.")
        return self


class UpdateOwnProfileRequest(BaseModel):
    """Request payload for an authenticated user updating their own profile."""

    model_config = ConfigDict(extra="forbid")

    name: CleanName | None = None
    email: NormalizedEmail | None = None


class ChangeOwnPasswordRequest(BaseModel):
    """Request payload for an authenticated user changing their own password."""

    current_password: str = Field(min_length=1)
    new_password: PasswordStr
    confirm_password: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_password_match(self) -> "ChangeOwnPasswordRequest":
        if self.new_password != self.confirm_password:
            raise ValueError("new_password and confirm_password do not match.")
        return self


class MessageResponse(BaseModel):
    """Standard operation confirmation response."""

    message: str
