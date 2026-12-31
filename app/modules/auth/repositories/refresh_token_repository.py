"""Database repository for RefreshToken persistence and revocation."""

import hashlib
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.modules.auth.models.refresh_token import RefreshToken


def hash_refresh_token(raw_token: str) -> str:
    """Compute a deterministic SHA-256 hex digest for a JWT refresh token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


class RefreshTokenRepository:
    """Data-access layer for RefreshToken entities."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self,
        *,
        user_id: int,
        raw_token: str,
        expires_at: datetime,
    ) -> RefreshToken:
        """Create and stage a hashed refresh token record."""
        record = RefreshToken(
            user_id=user_id,
            token_hash=hash_refresh_token(raw_token),
            expires_at=expires_at,
        )
        self.db.add(record)
        return record

    def get_by_raw_token(self, raw_token: str) -> RefreshToken | None:
        """Look up a refresh token record by its SHA-256 hash."""
        token_hash = hash_refresh_token(raw_token)
        return self.db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))

    def revoke(self, token_record: RefreshToken, revoked_at: datetime | None = None) -> None:
        """Mark a single refresh token as revoked."""
        token_record.revoked_at = revoked_at or datetime.now(timezone.utc)

    def revoke_all_for_user(self, user_id: int, revoked_at: datetime | None = None) -> int:
        """Revoke all currently unrevoked refresh tokens belonging to a user."""
        timestamp = revoked_at or datetime.now(timezone.utc)
        stmt = (
            update(RefreshToken)
            .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=timestamp)
        )
        result = self.db.execute(stmt)
        return int(result.rowcount or 0)
