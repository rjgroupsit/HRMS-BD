"""Reusable role-based permission dependency factories."""

from collections.abc import Callable
from typing import Any

from fastapi import Depends

from app.core.authentication import get_current_user_claims
from app.core.exceptions import ForbiddenException


def _extract_user_roles(user_claims: dict[str, Any]) -> set[str]:
    """Normalize role or roles claims from the authenticated token payload."""
    roles: set[str] = set()
    single_role = user_claims.get("role")
    if isinstance(single_role, str) and single_role:
        roles.add(single_role)

    multi_roles = user_claims.get("roles")
    if isinstance(multi_roles, (list, tuple, set)):
        for item in multi_roles:
            if isinstance(item, str) and item:
                roles.add(item)

    return roles


def require_roles(*allowed_roles: str) -> Callable[..., dict[str, Any]]:
    """Build a FastAPI dependency that verifies the caller has at least one allowed role."""
    normalized_allowed = {role for role in allowed_roles if role}

    def _check_roles(
        current_user: dict[str, Any] = Depends(get_current_user_claims),
    ) -> dict[str, Any]:
        if not normalized_allowed:
            return current_user

        caller_roles = _extract_user_roles(current_user)
        if not caller_roles.intersection(normalized_allowed):
            raise ForbiddenException("You do not have permission to perform this action.")
        return current_user

    return _check_roles


def require_role(role: str) -> Callable[..., dict[str, Any]]:
    """Build a FastAPI dependency that verifies the caller has a specific role."""
    return require_roles(role)
