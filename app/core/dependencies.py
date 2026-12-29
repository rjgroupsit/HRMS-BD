"""Reusable FastAPI dependencies shared across modules."""

from collections.abc import Generator
from typing import Annotated, Any

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.authentication import get_current_user_claims
from app.core.database import get_db


def get_db_session() -> Generator[Session, None, None]:
    """Yield a SQLAlchemy database session dependency."""
    yield from get_db()


def get_current_user(
    claims: dict[str, Any] = Depends(get_current_user_claims),
) -> dict[str, Any]:
    """Placeholder current-user dependency for future user-model integration."""
    return claims


DbSession = Annotated[Session, Depends(get_db_session)]
CurrentUser = Annotated[dict[str, Any], Depends(get_current_user)]
