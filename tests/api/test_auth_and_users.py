"""Comprehensive API tests for Authentication and User Management modules."""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.security import hash_password
from app.main import app
from app.modules.auth.models import RefreshToken  # noqa: F401
from app.modules.users.models import INITIAL_ROLES, Role, User


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """Create an isolated in-memory SQLite database seeded only for tests."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    testing_session_local = sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )
    session = testing_session_local()
    try:
        for role_data in INITIAL_ROLES:
            session.add(Role(**role_data, is_active=True))
        session.commit()
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient wired to the isolated test DB session."""

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


def _create_test_user(
    db: Session,
    *,
    name: str,
    email: str,
    password: str,
    role_name: str,
    is_active: bool = True,
) -> User:
    """Test-only helper to insert a user fixture without modifying the real database."""
    role = db.scalar(select(Role).where(Role.role_name == role_name))
    assert role is not None
    user = User(
        name=name,
        email=email.lower(),
        password_hash=hash_password(password),
        role_id=role.id,
        is_active=is_active,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _login_user(client: TestClient, email: str, password: str) -> dict:
    """Log in via API and return JSON body."""
    response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_all_11_endpoints_registered_in_openapi(client: TestClient) -> None:
    """Verify all 11 Auth and Users endpoints appear in Swagger/OpenAPI schema."""
    response = client.get("/openapi.json")
    assert response.status_code == 200
    paths = response.json()["paths"]

    expected_operations = {
        ("/api/v1/auth/login", "post"),
        ("/api/v1/auth/refresh", "post"),
        ("/api/v1/auth/logout", "post"),
        ("/api/v1/auth/me", "get"),
        ("/api/v1/users/", "post"),
        ("/api/v1/users/", "get"),
        ("/api/v1/users/{user_id}", "get"),
        ("/api/v1/users/{user_id}", "patch"),
        ("/api/v1/users/{user_id}/password", "patch"),
        ("/api/v1/users/me", "patch"),
        ("/api/v1/users/me/password", "patch"),
    }
    for path, method in expected_operations:
        assert path in paths, f"Missing OpenAPI path: {path}"
        assert method in paths[path], f"Missing OpenAPI method {method} on {path}"


def test_login_valid_and_invalid_credentials(client: TestClient, db_session: Session) -> None:
    """Verify valid login returns tokens/user/role and invalid credentials fail with 401."""
    _create_test_user(
        db_session,
        name="Test Employee",
        email="emp@rjgroups.com",
        password="Password123!",
        role_name="EMPLOYEE",
    )

    ok_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "EMP@rjgroups.com", "password": "Password123!"},
    )
    assert ok_resp.status_code == 200
    body = ok_resp.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["user"]["email"] == "emp@rjgroups.com"
    assert body["user"]["last_login_at"] is not None
    assert body["role"]["role_name"] == "EMPLOYEE"
    assert "password_hash" not in body["user"]

    bad_pw_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "emp@rjgroups.com", "password": "WrongPassword!"},
    )
    assert bad_pw_resp.status_code == 401

    unknown_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "missing@rjgroups.com", "password": "Password123!"},
    )
    assert unknown_resp.status_code == 401


def test_inactive_user_and_inactive_role_login_blocked(
    client: TestClient,
    db_session: Session,
) -> None:
    """Verify inactive user or user with inactive role cannot log in."""
    _create_test_user(
        db_session,
        name="Inactive User",
        email="inactive@rjgroups.com",
        password="Password123!",
        role_name="EMPLOYEE",
        is_active=False,
    )
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "inactive@rjgroups.com", "password": "Password123!"},
    )
    assert resp.status_code == 403

    hr_role = db_session.scalar(select(Role).where(Role.role_name == "HR"))
    assert hr_role is not None
    hr_role.is_active = False
    db_session.commit()

    _create_test_user(
        db_session,
        name="Inactive Role User",
        email="hr@rjgroups.com",
        password="Password123!",
        role_name="HR",
        is_active=True,
    )
    role_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "hr@rjgroups.com", "password": "Password123!"},
    )
    assert role_resp.status_code == 403


def test_refresh_token_rotation_and_revoked_reuse_rejected(
    client: TestClient,
    db_session: Session,
) -> None:
    """Verify refresh rotates tokens and rejects reuse of revoked or wrong-type tokens."""
    _create_test_user(
        db_session,
        name="Manager User",
        email="manager@rjgroups.com",
        password="Password123!",
        role_name="MANAGER",
    )
    login_data = _login_user(client, "manager@rjgroups.com", "Password123!")
    old_refresh = login_data["refresh_token"]
    access_token = login_data["access_token"]

    # Access token cannot be used on /auth/refresh
    wrong_type_resp = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": access_token},
    )
    assert wrong_type_resp.status_code == 401

    # Valid refresh rotates token pair
    refresh_resp = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": old_refresh},
    )
    assert refresh_resp.status_code == 200
    rotated = refresh_resp.json()
    assert rotated["access_token"]
    assert rotated["refresh_token"]
    assert rotated["refresh_token"] != old_refresh

    # Reusing revoked old refresh token must fail
    reuse_resp = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": old_refresh},
    )
    assert reuse_resp.status_code == 401


def test_logout_revokes_refresh_token_and_prevents_reuse(
    client: TestClient,
    db_session: Session,
) -> None:
    """Verify authenticated logout revokes the refresh token so it cannot be reused."""
    _create_test_user(
        db_session,
        name="Lead User",
        email="lead@rjgroups.com",
        password="Password123!",
        role_name="TEAM_LEAD",
    )
    login_data = _login_user(client, "lead@rjgroups.com", "Password123!")
    headers = {"Authorization": f"Bearer {login_data['access_token']}"}

    # Unauthenticated logout fails
    unauth_logout = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": login_data["refresh_token"]},
    )
    assert unauth_logout.status_code == 401

    logout_resp = client.post(
        "/api/v1/auth/logout",
        headers=headers,
        json={"refresh_token": login_data["refresh_token"]},
    )
    assert logout_resp.status_code == 200

    # Reusing logged-out refresh token fails
    refresh_after_logout = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": login_data["refresh_token"]},
    )
    assert refresh_after_logout.status_code == 401


def test_get_current_user_from_db(client: TestClient, db_session: Session) -> None:
    """Verify /auth/me returns DB-backed user info and rejects missing/refresh tokens."""
    _create_test_user(
        db_session,
        name="Director User",
        email="director@rjgroups.com",
        password="Password123!",
        role_name="DIRECTOR",
    )
    login_data = _login_user(client, "director@rjgroups.com", "Password123!")

    # Unauthenticated
    assert client.get("/api/v1/auth/me").status_code == 401

    # Refresh token passed as Bearer access token must fail
    bad_me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {login_data['refresh_token']}"},
    )
    assert bad_me.status_code == 401

    me_resp = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {login_data['access_token']}"},
    )
    assert me_resp.status_code == 200
    me = me_resp.json()
    assert me["email"] == "director@rjgroups.com"
    assert me["name"] == "Director User"
    assert me["is_active"] is True
    assert me["role"]["role_name"] == "DIRECTOR"
    assert "password_hash" not in me


def test_md_user_management_crud_filters_and_password_reset(
    client: TestClient,
    db_session: Session,
) -> None:
    """Verify MD-only create, duplicate email, invalid role, list, get, update, password reset."""
    md_user = _create_test_user(
        db_session,
        name="Test MD Fixture",
        email="md.fixture@rjgroups.com",
        password="MdPassword123!",
        role_name="MD",
    )
    md_tokens = _login_user(client, "md.fixture@rjgroups.com", "MdPassword123!")
    md_headers = {"Authorization": f"Bearer {md_tokens['access_token']}"}

    emp_role = db_session.scalar(select(Role).where(Role.role_name == "EMPLOYEE"))
    hr_role = db_session.scalar(select(Role).where(Role.role_name == "HR"))
    assert emp_role is not None and hr_role is not None

    # Create user
    create_resp = client.post(
        "/api/v1/users/",
        headers=md_headers,
        json={
            "name": "Alice Employee",
            "email": "alice@rjgroups.com",
            "password": "AlicePassword123!",
            "confirm_password": "AlicePassword123!",
            "role_id": emp_role.id,
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    created = create_resp.json()
    assert created["email"] == "alice@rjgroups.com"
    assert created["created_by"] == md_user.id
    assert created["role"]["role_name"] == "EMPLOYEE"
    assert "password_hash" not in created
    alice_id = created["id"]

    # Duplicate email fails with 409
    dup_resp = client.post(
        "/api/v1/users/",
        headers=md_headers,
        json={
            "name": "Alice Clone",
            "email": "ALICE@rjgroups.com",
            "password": "AlicePassword123!",
            "confirm_password": "AlicePassword123!",
            "role_id": emp_role.id,
        },
    )
    assert dup_resp.status_code == 409

    # Invalid role fails with 404
    invalid_role_resp = client.post(
        "/api/v1/users/",
        headers=md_headers,
        json={
            "name": "Bob Invalid Role",
            "email": "bob@rjgroups.com",
            "password": "BobPassword123!",
            "confirm_password": "BobPassword123!",
            "role_id": 99999,
        },
    )
    assert invalid_role_resp.status_code == 404

    # List users with pagination, search, role filter, active filter
    list_resp = client.get(
        "/api/v1/users/?page=1&page_size=10&search=alice&role_name=EMPLOYEE&is_active=true",
        headers=md_headers,
    )
    assert list_resp.status_code == 200
    listed = list_resp.json()
    assert listed["total"] == 1
    assert listed["items"][0]["email"] == "alice@rjgroups.com"
    assert "password_hash" not in listed["items"][0]

    # Get user by ID
    get_resp = client.get(f"/api/v1/users/{alice_id}", headers=md_headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == alice_id
    assert "password_hash" not in get_resp.json()

    # Non-MD cannot access MD-only endpoints
    alice_tokens = _login_user(client, "alice@rjgroups.com", "AlicePassword123!")
    alice_headers = {"Authorization": f"Bearer {alice_tokens['access_token']}"}
    assert client.get("/api/v1/users/", headers=alice_headers).status_code == 403
    assert client.get(f"/api/v1/users/{alice_id}", headers=alice_headers).status_code == 403
    assert (
        client.post(
            "/api/v1/users/",
            headers=alice_headers,
            json={
                "name": "Unauthorized Create",
                "email": "unauth@rjgroups.com",
                "password": "Password123!",
                "confirm_password": "Password123!",
                "role_id": emp_role.id,
            },
        ).status_code
        == 403
    )

    # MD changes Alice's password -> revokes Alice's existing refresh token
    pw_reset_resp = client.patch(
        f"/api/v1/users/{alice_id}/password",
        headers=md_headers,
        json={
            "new_password": "NewAlicePassword123!",
            "confirm_password": "NewAlicePassword123!",
        },
    )
    assert pw_reset_resp.status_code == 200

    # Alice's old refresh token is now revoked
    assert (
        client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": alice_tokens["refresh_token"]},
        ).status_code
        == 401
    )

    # Alice can log in with new password
    alice_new_tokens = _login_user(client, "alice@rjgroups.com", "NewAlicePassword123!")

    # MD updates Alice's role and deactivates Alice -> blocks refresh & login
    update_resp = client.patch(
        f"/api/v1/users/{alice_id}",
        headers=md_headers,
        json={
            "name": "Alice HR",
            "role_id": hr_role.id,
            "is_active": False,
        },
    )
    assert update_resp.status_code == 200
    updated = update_resp.json()
    assert updated["name"] == "Alice HR"
    assert updated["role"]["role_name"] == "HR"
    assert updated["is_active"] is False
    assert updated["updated_by"] == md_user.id
    assert updated["updated_at"] is not None

    assert (
        client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": alice_new_tokens["refresh_token"]},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "alice@rjgroups.com", "password": "NewAlicePassword123!"},
        ).status_code
        == 403
    )

    # Also verify an un-revoked refresh token is blocked when user is inactive in DB
    alice_db = db_session.get(User, alice_id)
    assert alice_db is not None
    alice_db.is_active = True
    db_session.commit()
    reactivated_tokens = _login_user(client, "alice@rjgroups.com", "NewAlicePassword123!")
    alice_db.is_active = False
    db_session.commit()
    assert (
        client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": reactivated_tokens["refresh_token"]},
        ).status_code
        == 403
    )


def test_self_service_update_profile_and_change_password(
    client: TestClient,
    db_session: Session,
) -> None:
    """Verify any authenticated user can update own name/email and password."""
    _create_test_user(
        db_session,
        name="Intern User",
        email="intern@rjgroups.com",
        password="InternPassword123!",
        role_name="INTERN",
    )
    _create_test_user(
        db_session,
        name="Other User",
        email="other@rjgroups.com",
        password="OtherPassword123!",
        role_name="EMPLOYEE",
    )
    tokens = _login_user(client, "intern@rjgroups.com", "InternPassword123!")
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    # Cannot inject role_id or is_active in /users/me
    forbidden_fields_resp = client.patch(
        "/api/v1/users/me",
        headers=headers,
        json={"name": "Hacked", "role_id": 1},
    )
    assert forbidden_fields_resp.status_code == 422

    # Duplicate email rejected
    dup_resp = client.patch(
        "/api/v1/users/me",
        headers=headers,
        json={"email": "other@rjgroups.com"},
    )
    assert dup_resp.status_code == 409

    # Update own name and email
    ok_profile = client.patch(
        "/api/v1/users/me",
        headers=headers,
        json={"name": "Intern Updated", "email": "intern.updated@rjgroups.com"},
    )
    assert ok_profile.status_code == 200
    assert ok_profile.json()["name"] == "Intern Updated"
    assert ok_profile.json()["email"] == "intern.updated@rjgroups.com"
    assert ok_profile.json()["role"]["role_name"] == "INTERN"

    # Wrong current password rejected
    bad_pw_resp = client.patch(
        "/api/v1/users/me/password",
        headers=headers,
        json={
            "current_password": "WrongPassword123!",
            "new_password": "NewInternPassword123!",
            "confirm_password": "NewInternPassword123!",
        },
    )
    assert bad_pw_resp.status_code == 400

    # Valid own password change revokes refresh tokens
    ok_pw_resp = client.patch(
        "/api/v1/users/me/password",
        headers=headers,
        json={
            "current_password": "InternPassword123!",
            "new_password": "NewInternPassword123!",
            "confirm_password": "NewInternPassword123!",
        },
    )
    assert ok_pw_resp.status_code == 200

    # Existing refresh token is revoked
    assert (
        client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": tokens["refresh_token"]},
        ).status_code
        == 401
    )

    # New password works for login
    new_login = _login_user(client, "intern.updated@rjgroups.com", "NewInternPassword123!")
    assert new_login["access_token"]
