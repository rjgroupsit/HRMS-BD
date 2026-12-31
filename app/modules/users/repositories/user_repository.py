"""Database repository for User persistence and querying."""

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.modules.users.models.role import Role
from app.modules.users.models.user import User


class UserRepository:
    """Data-access layer for User entities."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, user_id: int) -> User | None:
        """Fetch a user by ID with its role eagerly loaded."""
        stmt = select(User).options(joinedload(User.role)).where(User.id == user_id)
        return self.db.scalar(stmt)

    def get_by_email(self, email: str) -> User | None:
        """Fetch a user by normalized email with its role eagerly loaded."""
        normalized_email = email.strip().lower()
        stmt = (
            select(User)
            .options(joinedload(User.role))
            .where(func.lower(User.email) == normalized_email)
        )
        return self.db.scalar(stmt)

    def list_users(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        role_id: int | None = None,
        role_name: str | None = None,
        is_active: bool | None = None,
    ) -> tuple[list[User], int]:
        """Return paginated users matching optional search and filter criteria."""
        base_stmt = select(User).join(User.role).options(joinedload(User.role))

        filters = []
        if search:
            pattern = f"%{search.strip()}%"
            filters.append(or_(User.name.ilike(pattern), User.email.ilike(pattern)))
        if role_id is not None:
            filters.append(User.role_id == role_id)
        if role_name:
            filters.append(func.upper(Role.role_name) == role_name.strip().upper())
        if is_active is not None:
            filters.append(User.is_active.is_(is_active))

        if filters:
            base_stmt = base_stmt.where(*filters)

        count_stmt = select(func.count(User.id)).select_from(User).join(User.role)
        if filters:
            count_stmt = count_stmt.where(*filters)

        total = self.db.scalar(count_stmt) or 0
        offset = (page - 1) * page_size
        items_stmt = base_stmt.order_by(User.id.asc()).offset(offset).limit(page_size)
        items = list(self.db.scalars(items_stmt).unique().all())
        return items, int(total)

    def add(self, user: User) -> User:
        """Stage a new User entity in the current session."""
        self.db.add(user)
        return user
