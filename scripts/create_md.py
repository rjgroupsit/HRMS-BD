
"""One-time script to create the initial Managing Director account."""

import getpass
import sys
import traceback

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.core.database import SessionLocal
from app.core.security import hash_password

# Import all related models to register SQLAlchemy relationships
from app.modules.auth.models.refresh_token import RefreshToken
from app.modules.users.models.role import MD_ROLE_NAME, Role
from app.modules.users.models.user import User


def create_md_account() -> None:
    db = SessionLocal()

    try:
        print("\n===================================")
        print(" RJ GROUPS HRMS - MD ACCOUNT SETUP")
        print("===================================\n")

        # 1. Check whether an MD account already exists
        existing_md = db.execute(
            select(User)
            .join(Role, User.role_id == Role.id)
            .where(Role.role_name == MD_ROLE_NAME)
        ).scalar_one_or_none()

        if existing_md:
            print("An MD account already exists.")
            print(f"Registered email: {existing_md.email}")
            print("Duplicate MD account creation is not allowed.")
            return

        # 2. Find the MD role
        md_role = db.execute(
            select(Role).where(
                Role.role_name == MD_ROLE_NAME,
                Role.is_active.is_(True),
            )
        ).scalar_one_or_none()

        if not md_role:
            print("MD role not found or inactive.")
            print("Please check whether the roles migration was executed.")
            return

        # 3. Get MD details
        name = input("Enter MD Name: ").strip()
        email = input("Enter MD Email / Username: ").strip().lower()

        if not name or not email:
            print("Name and email are required.")
            return

        # 4. Check duplicate email
        existing_email = db.execute(
            select(User).where(User.email == email)
        ).scalar_one_or_none()

        if existing_email:
            print("This email is already registered.")
            return

        # 5. Get password securely
        password = getpass.getpass("Enter MD Password: ")
        confirm_password = getpass.getpass("Confirm MD Password: ")

        if not password:
            print("Password cannot be empty.")
            return

        if password != confirm_password:
            print("Passwords do not match.")
            return

        # 6. Hash password using existing security function
        hashed_password = hash_password(password)

        # 7. Create MD user
        md_user = User(
            name=name,
            email=email,
            password_hash=hashed_password,
            role_id=md_role.id,
            is_active=True,
            created_by=None,
            updated_by=None,
        )

        db.add(md_user)

        # 8. Save to PostgreSQL
        db.commit()
        db.refresh(md_user)

        print("\n===================================")
        print(" MD ACCOUNT CREATED SUCCESSFULLY")
        print("===================================")
        print(f"User ID : {md_user.id}")
        print(f"Name    : {md_user.name}")
        print(f"Email   : {md_user.email}")
        print(f"Role    : {md_role.role_name}")
        print(f"Active  : {md_user.is_active}")
        print("Password: Stored securely as a hash.")
        print("===================================\n")

    except SQLAlchemyError as exc:
        db.rollback()

        print("\n========== DATABASE ERROR ==========")
        print(repr(exc))
        traceback.print_exc()
        print("====================================")

        sys.exit(1)

    except Exception as exc:
        db.rollback()

        print("\n========== UNEXPECTED ERROR ==========")
        print(repr(exc))
        traceback.print_exc()
        print("======================================")

        sys.exit(1)

    finally:
        db.close()


if __name__ == "__main__":
    create_md_account()