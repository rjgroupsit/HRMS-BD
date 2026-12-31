"""User management and self-service API router."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.dependencies import get_current_active_user, require_md_user
from app.modules.users.models.user import User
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
from app.modules.users.services.user_service import UserService

router = APIRouter()


@router.patch(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Update own profile",
)
def update_own_profile(
    payload: UpdateOwnProfileRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Allow the authenticated user to update their own name and email."""
    return UserService(db).update_own_profile(payload, current_user)


@router.patch(
    "/me/password",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Change own password",
)
def change_own_password(
    payload: ChangeOwnPasswordRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Allow the authenticated user to change their own password and revoke active refresh tokens."""
    return UserService(db).change_own_password(payload, current_user)


@router.post(
    "/",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new user (MD only)",
)
def create_user(
    payload: UserCreateRequest,
    current_md: User = Depends(require_md_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Create a new user account with a validated role (MD only)."""
    return UserService(db).create_user(payload, actor=current_md)


@router.get(
    "/",
    response_model=UserListResponse,
    status_code=status.HTTP_200_OK,
    summary="List users with pagination and filters (MD only)",
)
def list_users(
    page: int = Query(1, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(20, ge=1, le=100, description="Number of users per page"),
    search: str | None = Query(None, description="Search by user name or email"),
    role_id: int | None = Query(None, gt=0, description="Filter by role ID"),
    role_name: str | None = Query(None, description="Filter by role name"),
    is_active: bool | None = Query(None, description="Filter by active status"),
    _current_md: User = Depends(require_md_user),
    db: Session = Depends(get_db),
) -> UserListResponse:
    """List paginated user accounts with optional search and filtering (MD only)."""
    return UserService(db).list_users(
        page=page,
        page_size=page_size,
        search=search,
        role_id=role_id,
        role_name=role_name,
        is_active=is_active,
    )


@router.get(
    "/{user_id}",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Get user by ID (MD only)",
)
def get_user(
    user_id: int,
    _current_md: User = Depends(require_md_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Retrieve user details by ID without password_hash (MD only)."""
    return UserService(db).get_user_by_id(user_id)


@router.patch(
    "/{user_id}",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Update user by ID (MD only)",
)
def update_user(
    user_id: int,
    payload: UserUpdateRequest,
    current_md: User = Depends(require_md_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Update a user's name, email, role, or active status (MD only)."""
    return UserService(db).update_user(user_id, payload, actor=current_md)


@router.patch(
    "/{user_id}/password",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Change another user's password (MD only)",
)
def change_user_password(
    user_id: int,
    payload: AdminChangePasswordRequest,
    current_md: User = Depends(require_md_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Reset another user's password and revoke their refresh tokens (MD only)."""
    return UserService(db).change_user_password(user_id, payload, actor=current_md)
