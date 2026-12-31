"""Authentication API router."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.auth.dependencies import get_current_active_user
from app.modules.auth.schemas.auth import (
    CurrentUserResponse,
    LoginRequest,
    LoginResponse,
    LogoutRequest,
    RefreshTokenRequest,
    TokenPairResponse,
)
from app.modules.auth.services.auth_service import AuthService
from app.modules.users.models.user import User
from app.modules.users.schemas.user import MessageResponse

router = APIRouter()


@router.post(
    "/login",
    response_model=LoginResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate user and issue JWT tokens",
)
def login(
    payload: LoginRequest,
    db: Session = Depends(get_db),
) -> LoginResponse:
    """Authenticate a user by email and password and return access and refresh tokens."""
    return AuthService(db).login(payload)


@router.post(
    "/refresh",
    response_model=TokenPairResponse,
    status_code=status.HTTP_200_OK,
    summary="Rotate refresh token and issue new token pair",
)
def refresh_token(
    payload: RefreshTokenRequest,
    db: Session = Depends(get_db),
) -> TokenPairResponse:
    """Validate an active refresh token, revoke it, and return rotated JWT tokens."""
    return AuthService(db).refresh_tokens(payload)


@router.post(
    "/logout",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Log out and revoke refresh token",
)
def logout(
    payload: LogoutRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Revoke the authenticated user's refresh token to prevent reuse."""
    return AuthService(db).logout(payload, current_user)


@router.get(
    "/me",
    response_model=CurrentUserResponse,
    status_code=status.HTTP_200_OK,
    summary="Get authenticated current user",
)
def get_me(
    current_user: User = Depends(get_current_active_user),
) -> CurrentUserResponse:
    """Return the authenticated user's profile retrieved from the database."""
    return AuthService.get_current_user_profile(current_user)
