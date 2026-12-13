"""M4: login, JWTs, role enforcement and the first Admin command."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import jwt
import pytest
import yaml
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.api import health
from backend.auth import (
    ALGORITHM,
    create_access_token,
    decode_access_token,
    hash_password,
    login_limiter,
    verify_password,
)
from backend.create_admin import create_admin
from backend.db.models import Base, User
from backend.db.session import get_db
from backend.main import app
from backend.schemas import Role
from backend.settings import get_settings

ROOT = Path(__file__).resolve().parent.parent.parent
SPEC = ROOT / "backend" / "contracts" / "openapi.yaml"
PASSWORD = "correct horse battery staple"


@pytest.fixture()
def session_factory():
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    try:
        yield factory
    finally:
        engine.dispose()


@pytest.fixture()
def users(session_factory):
    with session_factory() as session:
        people = {}
        for role in ("tester", "analyst", "admin"):
            user = User(
                name=role.title(),
                email=f"{role}@example.com",
                role=role,
                password_hash=hash_password(PASSWORD),
            )
            session.add(user)
            people[role] = user
        session.commit()
    return people


@pytest.fixture()
def auth_client(session_factory, monkeypatch: pytest.MonkeyPatch):
    def override_get_db():
        with session_factory() as session:
            yield session

    monkeypatch.setattr(health, "check_database", lambda: "ok")
    monkeypatch.setattr(health, "check_ollama", lambda: "unavailable")
    app.dependency_overrides[get_db] = override_get_db
    login_limiter.reset_all()
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)
        login_limiter.reset_all()


def login(client: TestClient, email: str, password: str = PASSWORD):
    return client.post(
        "/api/auth/login", json={"email": email, "password": password}
    )


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_login_returns_a_signed_token(auth_client, users):
    response = login(auth_client, "tester@example.com")

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["role"] == "tester"
    assert body["expires_in"] == get_settings().jwt_expire_minutes * 60

    principal = decode_access_token(body["access_token"])
    assert principal.id == users["tester"].id
    assert principal.role is Role.TESTER

    payload = jwt.decode(
        body["access_token"],
        get_settings().jwt_secret,
        algorithms=[ALGORITHM],
    )
    assert payload["sub"] == str(users["tester"].id)


def test_wrong_password_and_unknown_email_look_the_same(auth_client, users):
    wrong = login(auth_client, "tester@example.com", "wrong password")
    unknown = login(auth_client, "nobody@example.com", PASSWORD)

    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json() == {
        "error": {
            "code": "unauthorized",
            "message": "Wrong email or password.",
        }
    }
    assert "tester@example.com" not in wrong.text
    assert "nobody@example.com" not in unknown.text


def test_inactive_user_cannot_log_in(auth_client, users, session_factory):
    with session_factory() as session:
        user = session.get(User, users["tester"].id)
        user.is_active = False
        session.commit()

    response = login(auth_client, "tester@example.com")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_repeated_failures_return_429(auth_client, users):
    for _ in range(5):
        assert login(auth_client, "tester@example.com", "wrong").status_code == 401

    blocked = login(auth_client, "tester@example.com")

    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "too_many_requests"
    assert blocked.headers["retry-after"] == "60"


def test_missing_invalid_and_expired_tokens_are_401(auth_client, users):
    missing = auth_client.get("/api/policy")
    invalid = auth_client.get("/api/policy", headers=bearer("not-a-token"))

    expired_token = jwt.encode(
        {
            "sub": str(users["admin"].id),
            "role": "admin",
            "name": "Admin",
            "email": "admin@example.com",
            "exp": datetime.now(timezone.utc) - timedelta(minutes=1),
        },
        get_settings().jwt_secret,
        algorithm=ALGORITHM,
    )
    expired = auth_client.get("/api/policy", headers=bearer(expired_token))

    assert missing.status_code == invalid.status_code == expired.status_code == 401
    assert missing.json()["error"]["code"] == "unauthorized"


def test_wrong_role_is_403(auth_client, users):
    token = create_access_token(users["tester"])

    response = auth_client.get("/api/proposals", headers=bearer(token))

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


def test_role_matrix_matches_the_contract(auth_client, users):
    spec = yaml.safe_load(SPEC.read_text())

    for path, operations in spec["paths"].items():
        for method, operation in operations.items():
            if not isinstance(operation, dict) or operation.get("x-phase") != 2:
                continue

            url = path.replace("{id}", str(uuid4()))
            roles = operation["x-roles"]
            success = {
                int(code)
                for code in operation["responses"]
                if code.startswith("2")
            }
            body = (
                {"email": "admin@example.com", "password": PASSWORD}
                if path == "/api/auth/login"
                else None
            )

            if roles == ["public"]:
                response = auth_client.request(
                    method, url, json=body
                )
                assert response.status_code in success, (method, path)
                for role in Role:
                    response = auth_client.request(
                        method,
                        url,
                        json=body,
                        headers=bearer(create_access_token(users[role.value])),
                    )
                    assert response.status_code in success, (
                        method,
                        path,
                        role.value,
                    )
                continue

            anonymous = auth_client.request(method, url, json=body)
            assert anonymous.status_code == 401, (method, path)

            for role in Role:
                response = auth_client.request(
                    method,
                    url,
                    json=body,
                    headers=bearer(create_access_token(users[role.value])),
                )
                if role.value in roles:
                    # Real handlers (from M6 on) can legitimately answer 404
                    # for the random {id} this loop uses, or 422 when the
                    # matrix sends no body. Both prove the role check passed;
                    # 401 and 403 are the outcomes this test is about.
                    assert response.status_code in success | {404, 422}, (
                        method,
                        path,
                        role.value,
                    )
                else:
                    assert response.status_code == 403, (
                        method,
                        path,
                        role.value,
                    )


def test_create_admin_hashes_the_password(session_factory):
    with session_factory() as session:
        user = create_admin(session, "Root", "ROOT@example.com", PASSWORD)

        assert user.role == "admin"
        assert user.email == "root@example.com"
        assert user.password_hash != PASSWORD
        assert user.password_hash.startswith("$argon2")
        assert verify_password(PASSWORD, user.password_hash)

        with pytest.raises(ValueError):
            create_admin(session, "Other", "root@example.com", PASSWORD)
