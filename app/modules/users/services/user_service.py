"""Business logic for user management and self-service profile/password updates."""

import math
from datetime import datetime, timezone

from fastapi import status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import AppException, BadRequestException, NotFoundException
from app.core.security import hash_password, verify_password
from app.modules.auth.repositories.refresh_token_repository import RefreshTokenRepository
from app.modules.users.models.user import User
from app.modules.users.repositories.role_repository import RoleRepository
from app.modules.users.repositories.user_repository import UserRepository
from app.modules.users.schemas.user import (
    AdminChangePasswordRequest,
    ChangeOwnPasswordRequest,
    MessageResponse,
    UpdateOwnProfileRequest,
    UserCreateRequest,
    UserListResponse,
    UserResponse,
    UserUpdateRequest,
)


class UserService:
    """Service layer for MD user administration and authenticated self-service."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.user_repo = UserRepository(db)
        self.role_repo = RoleRepository(db)
        self.refresh_token_repo = RefreshTokenRepository(db)

    def _ensure_email_available(self, email: str, *, exclude_user_id: int | None = None) -> None:
        """Raise 409 Conflict if the normalized email already belongs to another user."""
        existing = self.user_repo.get_by_email(email)
        if existing is not None and existing.id != exclude_user_id:
            raise AppException(
                message="A user with this email already exists.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="CONFLICT",
            )

    def _validate_active_role(self, role_id: int) -> int:
        """Ensure the target role exists and is active."""
        role = self.role_repo.get_by_id(role_id)
        if role is None:
            raise NotFoundException("Role not found.")
        if not role.is_active:
            raise BadRequestException("Selected role is inactive.")
        return role.id

    def create_user(self, payload: UserCreateRequest, actor: User) -> UserResponse:
        """Create a new user account (MD only)."""
        self._ensure_email_available(payload.email)
        validated_role_id = self._validate_active_role(payload.role_id)

        user = User(
            name=payload.name,
            email=payload.email,
            password_hash=hash_password(payload.password),
            role_id=validated_role_id,
            is_active=True,
            created_by=actor.id,
        )
        self.user_repo.add(user)
        try:
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise AppException(
                message="A user with this email already exists.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="CONFLICT",
            ) from exc

        created = self.user_repo.get_by_id(user.id)
        if created is None:
            raise NotFoundException("Created user could not be retrieved.")
        return UserResponse.model_validate(created)

    def list_users(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        role_id: int | None = None,
        role_name: str | None = None,
        is_active: bool | None = None,
    ) -> UserListResponse:
        """List users with pagination, search, and role/active filtering (MD only)."""
        items, total = self.user_repo.list_users(
            page=page,
            page_size=page_size,
            search=search,
            role_id=role_id,
            role_name=role_name,
            is_active=is_active,
        )
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return UserListResponse(
            items=[UserResponse.model_validate(item) for item in items],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    def get_user_by_id(self, user_id: int) -> UserResponse:
        """Retrieve a single user by ID (MD only)."""
        user = self.user_repo.get_by_id(user_id)
        if user is None:
            raise NotFoundException("User not found.")
        return UserResponse.model_validate(user)

    def update_user(
        self,
        user_id: int,
        payload: UserUpdateRequest,
        actor: User,
    ) -> UserResponse:
        """Update an existing user's details, role, or active status (MD only)."""
        if not payload.model_fields_set:
            raise BadRequestException("At least one field must be provided for update.")

        user = self.user_repo.get_by_id(user_id)
        if user is None:
            raise NotFoundException("User not found.")

        if payload.email is not None:
            self._ensure_email_available(payload.email, exclude_user_id=user.id)
            user.email = payload.email
        if payload.name is not None:
            user.name = payload.name
        if payload.role_id is not None:
            user.role_id = self._validate_active_role(payload.role_id)

        now = datetime.now(timezone.utc)
        if payload.is_active is not None:
            user.is_active = payload.is_active
            if not payload.is_active:
                self.refresh_token_repo.revoke_all_for_user(user.id, revoked_at=now)

        user.updated_at = now
        user.updated_by = actor.id

        try:
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise AppException(
                message="A user with this email already exists.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="CONFLICT",
            ) from exc

        self.db.expire(user)
        updated = self.user_repo.get_by_id(user.id)
        if updated is None:
            raise NotFoundException("Updated user could not be retrieved.")
        return UserResponse.model_validate(updated)

    def change_user_password(
        self,
        user_id: int,
        payload: AdminChangePasswordRequest,
        actor: User,
    ) -> MessageResponse:
        """Reset another user's password and revoke their active refresh tokens (MD only)."""
        user = self.user_repo.get_by_id(user_id)
        if user is None:
            raise NotFoundException("User not found.")

        now = datetime.now(timezone.utc)
        user.password_hash = hash_password(payload.new_password)
        user.updated_at = now
        user.updated_by = actor.id
        self.refresh_token_repo.revoke_all_for_user(user.id, revoked_at=now)
        self.db.commit()
        return MessageResponse(message="User password updated successfully.")

    def update_own_profile(
        self,
        payload: UpdateOwnProfileRequest,
        current_user: User,
    ) -> UserResponse:
        """Allow an authenticated user to update their own name or email."""
        if not payload.model_fields_set:
            raise BadRequestException("At least one field must be provided for update.")

        if payload.email is not None:
            self._ensure_email_available(payload.email, exclude_user_id=current_user.id)
            current_user.email = payload.email
        if payload.name is not None:
            current_user.name = payload.name

        current_user.updated_at = datetime.now(timezone.utc)
        current_user.updated_by = current_user.id

        try:
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise AppException(
                message="A user with this email already exists.",
                status_code=status.HTTP_409_CONFLICT,
                error_code="CONFLICT",
            ) from exc

        updated = self.user_repo.get_by_id(current_user.id)
        if updated is None:
            raise NotFoundException("Updated user could not be retrieved.")
        return UserResponse.model_validate(updated)

    def change_own_password(
        self,
        payload: ChangeOwnPasswordRequest,
        current_user: User,
    ) -> MessageResponse:
        """Allow an authenticated user to change their own password and revoke tokens."""
        if not verify_password(payload.current_password, current_user.password_hash):
            raise BadRequestException("Current password is incorrect.")

        now = datetime.now(timezone.utc)
        current_user.password_hash = hash_password(payload.new_password)
        current_user.updated_at = now
        current_user.updated_by = current_user.id
        self.refresh_token_repo.revoke_all_for_user(current_user.id, revoked_at=now)
        self.db.commit()
        return MessageResponse(message="Password updated successfully.")
