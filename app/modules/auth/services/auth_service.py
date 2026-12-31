"""Business logic for authentication, token rotation, logout, and current user."""

import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenException, UnauthorizedException
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    verify_password,
)
from app.modules.auth.repositories.refresh_token_repository import RefreshTokenRepository
from app.modules.auth.schemas.auth import (
    AuthUserResponse,
    CurrentUserResponse,
    LoginRequest,
    LoginResponse,
    LogoutRequest,
    RefreshTokenRequest,
    TokenPairResponse,
)
from app.modules.users.models.user import User
from app.modules.users.repositories.user_repository import UserRepository
from app.modules.users.schemas.user import MessageResponse, RoleResponse


def _normalize_utc(dt: datetime) -> datetime:
    """Ensure a datetime is timezone-aware in UTC for safe comparisons across DB dialects."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _extract_token_expiry(raw_token: str) -> datetime:
    """Read the expiration timestamp from a newly created JWT refresh token."""
    payload = decode_token(raw_token, expected_type="refresh")
    exp_claim = payload.get("exp")
    if isinstance(exp_claim, (int, float)):
        return datetime.fromtimestamp(exp_claim, tz=timezone.utc)
    if isinstance(exp_claim, datetime):
        return _normalize_utc(exp_claim)
    raise UnauthorizedException("Refresh token expiration claim is invalid.")


class AuthService:
    """Service orchestrating authentication workflows."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.user_repo = UserRepository(db)
        self.refresh_token_repo = RefreshTokenRepository(db)

    def _issue_token_pair(self, user: User) -> tuple[str, str]:
        """Generate an access/refresh JWT pair and stage the hashed refresh token."""
        access_token = create_access_token(
            subject=user.id,
            additional_claims={
                "role": user.role.role_name,
                "email": user.email,
            },
        )
        refresh_token = create_refresh_token(
            subject=user.id,
            additional_claims={"jti": uuid.uuid4().hex},
        )
        expires_at = _extract_token_expiry(refresh_token)
        self.refresh_token_repo.create(
            user_id=user.id,
            raw_token=refresh_token,
            expires_at=expires_at,
        )
        return access_token, refresh_token

    def login(self, payload: LoginRequest) -> LoginResponse:
        """Authenticate user credentials, validate active status, and issue tokens."""
        user = self.user_repo.get_by_email(payload.email)
        if user is None or not verify_password(payload.password, user.password_hash):
            raise UnauthorizedException("Invalid email or password.")
        if not user.is_active:
            raise ForbiddenException("User account is inactive.")
        if user.role is None or not user.role.is_active:
            raise ForbiddenException("User role is inactive.")

        user.last_login_at = datetime.now(timezone.utc)
        access_token, refresh_token = self._issue_token_pair(user)
        self.db.commit()
        self.db.refresh(user)

        role_data = RoleResponse.model_validate(user.role)
        return LoginResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            user=AuthUserResponse.model_validate(user),
            role=role_data,
        )

    def refresh_tokens(self, payload: RefreshTokenRequest) -> TokenPairResponse:
        """Validate a refresh token, rotate it securely, and revoke the old token."""
        jwt_payload = decode_token(payload.refresh_token, expected_type="refresh")

        token_record = self.refresh_token_repo.get_by_raw_token(payload.refresh_token)
        if token_record is None:
            raise UnauthorizedException("Invalid refresh token.")
        if token_record.revoked_at is not None:
            raise UnauthorizedException("Refresh token has been revoked.")

        now = datetime.now(timezone.utc)
        if _normalize_utc(token_record.expires_at) <= now:
            raise UnauthorizedException("Refresh token has expired.")

        if str(token_record.user_id) != str(jwt_payload.get("sub")):
            raise UnauthorizedException("Refresh token subject mismatch.")

        user = self.user_repo.get_by_id(token_record.user_id)
        if user is None:
            raise UnauthorizedException("User associated with token no longer exists.")
        if not user.is_active:
            raise ForbiddenException("User account is inactive.")
        if user.role is None or not user.role.is_active:
            raise ForbiddenException("User role is inactive.")

        self.refresh_token_repo.revoke(token_record, revoked_at=now)
        access_token, new_refresh_token = self._issue_token_pair(user)
        self.db.commit()

        return TokenPairResponse(
            access_token=access_token,
            refresh_token=new_refresh_token,
            token_type="bearer",
        )

    def logout(self, payload: LogoutRequest, current_user: User) -> MessageResponse:
        """Revoke the supplied refresh token belonging to the authenticated user."""
        jwt_payload = decode_token(payload.refresh_token, expected_type="refresh")

        token_record = self.refresh_token_repo.get_by_raw_token(payload.refresh_token)
        if token_record is None:
            raise UnauthorizedException("Invalid refresh token.")
        if token_record.user_id != current_user.id or str(jwt_payload.get("sub")) != str(current_user.id):
            raise ForbiddenException("Refresh token does not belong to the authenticated user.")
        if token_record.revoked_at is not None:
            raise UnauthorizedException("Refresh token has already been revoked.")

        self.refresh_token_repo.revoke(token_record)
        self.db.commit()
        return MessageResponse(message="Successfully logged out.")

    @staticmethod
    def get_current_user_profile(current_user: User) -> CurrentUserResponse:
        """Map the DB-loaded authenticated user to the /auth/me response schema."""
        return CurrentUserResponse.model_validate(current_user)
