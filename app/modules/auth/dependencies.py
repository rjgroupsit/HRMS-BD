"""Authentication and role-authorization FastAPI dependencies."""

from typing import Any

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.authentication import get_current_user_claims
from app.core.database import get_db
from app.core.exceptions import ForbiddenException, UnauthorizedException
from app.modules.users.models.role import MD_ROLE_NAME
from app.modules.users.models.user import User
from app.modules.users.repositories.user_repository import UserRepository


def get_current_active_user(
    claims: dict[str, Any] = Depends(get_current_user_claims),
    db: Session = Depends(get_db),
) -> User:
    """Resolve and validate the authenticated active user and role from the database."""
    raw_sub = claims.get("sub")
    try:
        user_id = int(str(raw_sub))
    except (TypeError, ValueError) as exc:
        raise UnauthorizedException("Invalid authentication token subject.") from exc

    user = UserRepository(db).get_by_id(user_id)
    if user is None:
        raise UnauthorizedException("Authenticated user not found.")
    if not user.is_active:
        raise ForbiddenException("User account is inactive.")
    if user.role is None or not user.role.is_active:
        raise ForbiddenException("User role is inactive.")

    return user


def require_md_user(
    current_user: User = Depends(get_current_active_user),
) -> User:
    """Ensure the authenticated user holds the active MD role."""
    if current_user.role is None or current_user.role.role_name != MD_ROLE_NAME:
        raise ForbiddenException("Only MD is authorized to perform this action.")
    return current_user
