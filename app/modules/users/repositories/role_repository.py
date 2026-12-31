"""Database repository for Role queries."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.users.models.role import Role


class RoleRepository:
    """Data-access layer for Role entities."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, role_id: int) -> Role | None:
        """Fetch a role by primary key."""
        return self.db.scalar(select(Role).where(Role.id == role_id))

    def get_by_name(self, role_name: str) -> Role | None:
        """Fetch a role by unique role_name."""
        return self.db.scalar(select(Role).where(Role.role_name == role_name))
