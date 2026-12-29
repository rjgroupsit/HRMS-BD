"""Centralized Bearer token extraction and JWT authentication dependencies."""

from typing import Any

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.exceptions import UnauthorizedException
from app.core.security import decode_token

bearer_scheme = HTTPBearer(auto_error=False)


def get_bearer_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> str:
    """Extract a Bearer token from the Authorization header."""
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise UnauthorizedException("Authentication credentials were not provided.")
    return credentials.credentials


def get_current_user_claims(token: str = Depends(get_bearer_token)) -> dict[str, Any]:
    """Validate an access JWT and return its decoded claims without querying a user model."""
    payload = decode_token(token, expected_type="access")
    if not payload.get("sub"):
        raise UnauthorizedException("Token subject claim is missing.")
    return payload
