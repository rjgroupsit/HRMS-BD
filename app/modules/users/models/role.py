"""SQLAlchemy model for system roles."""

from datetime import datetime, timezone
from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy import Boolean, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.modules.users.models.user import User

MD_ROLE_NAME = "MD"

INITIAL_ROLES: tuple[dict[str, str], ...] = (
    {"role_name": "MD", "description": "Managing Director with full system and user management access."},
    {"role_name": "DIRECTOR", "description": "Director level executive role."},
    {"role_name": "HR", "description": "Human Resources management role."},
    {"role_name": "IT_HEAD", "description": "Head of IT operations and systems."},
    {"role_name": "GENERAL_MANAGER", "description": "General Manager overseeing departments and operations."},
    {"role_name": "MANAGER", "description": "Department or project manager."},
    {"role_name": "TEAM_LEAD", "description": "Team lead supervising project teams."},
    {"role_name": "EMPLOYEE", "description": "Standard full-time employee."},
    {"role_name": "INTERNSHIP_TRAINER", "description": "Trainer supervising internship programs."},
    {"role_name": "INTERN", "description": "Intern participating in training programs."},
)


class Role(Base):
    """Role lookup table defining authorization roles."""

    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    role_name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=sa.true(),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        server_default=sa.func.now(),
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        onupdate=lambda: datetime.now(timezone.utc),
    )

    users: Mapped[list["User"]] = relationship("User", back_populates="role")
