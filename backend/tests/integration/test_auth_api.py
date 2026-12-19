from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.password import get_password_hash, verify_password
from app.core.tokens import create_access_token, decode_access_token
from app.db.session import get_db
from app.main import app
from app.models import Role, User
from app.models.user import UserStatus
from app.services import auth_service

pytestmark = pytest.mark.mysql

TEST_PASSWORD = "CampusVenue-Test-Password-2026!"
LOGIN_URL = "/api/v1/auth/login"
REGISTER_URL = "/api/v1/auth/register"
ME_URL = "/api/v1/auth/me"


@pytest.fixture(scope="module")
def password_hash() -> str:
    return get_password_hash(TEST_PASSWORD)


@pytest.fixture
def roles(db_session: Session) -> dict[str, Role]:
    existing = {
        role.code: role
        for role in db_session.scalars(
            select(Role).where(Role.code.in_(("USER", "ADMIN")))
        )
    }
    defaults = {
        "USER": "普通用户",
        "ADMIN": "管理员",
    }
    for code, name in defaults.items():
        if code not in existing:
            existing[code] = Role(code=code, name=name)
            db_session.add(existing[code])
    db_session.flush()
    return existing


@pytest.fixture
def client(
    db_session: Session,
    roles: dict[str, Role],
) -> Iterator[TestClient]:
    del roles
    previous_overrides = dict(app.dependency_overrides)
    app.dependency_overrides[get_db] = lambda: db_session
    try:
        with TestClient(app, raise_server_exceptions=False) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)


def _add_user(
    session: Session,
    role: Role,
    username: str,
    password_hash: str,
    *,
    status: str = UserStatus.ACTIVE.value,
) -> User:
    user = User(
        username=username,
        password_hash=password_hash,
        role=role,
        status=status,
    )
    session.add(user)
    session.flush()
    return user


def _authorization(user_id: int) -> dict[str, str]:
    token = create_access_token(user_id)
    return {"Authorization": f"Bearer {token}"}


def _raw_token(claims: dict[str, Any]) -> str:
    settings = get_settings()
    return jwt.encode(
        claims,
        settings.jwt_secret_key.get_secret_value(),
        algorithm="HS256",
    )


def _registration_payload(username: str = "new_student") -> dict[str, object]:
    return {
        "username": username,
        "password": TEST_PASSWORD,
        "real_name": "测试学生",
        "student_no": "20260001",
        "email": "student@example.edu.cn",
        "phone": "13800000000",
    }


def test_register_creates_active_user_with_user_role_and_hashed_password(
    client: TestClient,
    db_session: Session,
) -> None:
    response = client.post(REGISTER_URL, json=_registration_payload())

    assert response.status_code == 201
    body = response.json()
    assert body["username"] == "new_student"
    assert body["status"] == UserStatus.ACTIVE.value
    assert body["role"]["code"] == "USER"
    assert "password" not in body
    assert "password_hash" not in body
    assert TEST_PASSWORD not in response.text

    user = db_session.scalar(
        select(User)
        .options(selectinload(User.role))
        .where(User.username == "new_student")
    )
    assert user is not None
    assert user.role.code == "USER"
    assert user.password_hash != TEST_PASSWORD
    assert verify_password(TEST_PASSWORD, user.password_hash) is True


def test_duplicate_username_registration_returns_conflict(
    client: TestClient,
    db_session: Session,
) -> None:
    first = client.post(REGISTER_URL, json=_registration_payload("duplicate_user"))
    second = client.post(REGISTER_URL, json=_registration_payload("duplicate_user"))

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json() == {"detail": "用户名已被使用"}
    count = db_session.scalar(
        select(func.count())
        .select_from(User)
        .where(User.username == "duplicate_user")
    )
    assert count == 1


def test_registration_recovers_from_concurrent_unique_constraint_conflict(
    client: TestClient,
    db_session: Session,
    roles: dict[str, Role],
    password_hash: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _add_user(
        db_session,
        roles["USER"],
        "racing_user",
        password_hash,
    )
    monkeypatch.setattr(
        auth_service,
        "_username_exists",
        lambda session, username: False,
    )

    response = client.post(REGISTER_URL, json=_registration_payload("racing_user"))

    assert response.status_code == 409
    assert response.json() == {"detail": "用户名已被使用"}
    # The isolation fixture keeps the seeded user inside the outer transaction,
    # so the service rollback also removes that uncommitted setup row. A fresh
    # query proves the failed session was rolled back and remains usable.
    assert db_session.scalar(select(func.count()).select_from(User)) == 0


@pytest.mark.parametrize(
    "extra_fields",
    [
        {"role": "ADMIN"},
        {"role_id": 1},
        {"is_admin": True},
    ],
)
def test_registration_cannot_assign_privileged_fields(
    extra_fields: dict[str, object],
    client: TestClient,
    db_session: Session,
) -> None:
    payload = _registration_payload("role_spoof_user")
    payload.update(extra_fields)

    response = client.post(REGISTER_URL, json=payload)

    assert response.status_code == 400
    assert db_session.scalar(select(func.count()).select_from(User)) == 0


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("username", "ab"),
        ("username", "has space"),
        ("password", "short"),
        ("password", "密" * 25),
        ("email", "not-an-email"),
        ("real_name", "名" * 51),
    ],
)
def test_registration_validates_input_without_echoing_secrets(
    field: str,
    value: str,
    client: TestClient,
) -> None:
    payload = _registration_payload("invalid_input_user")
    payload[field] = value

    response = client.post(REGISTER_URL, json=payload)

    assert response.status_code == 400
    assert response.json()["detail"] == "请求参数不合法"
    assert '"input"' not in response.text
    assert TEST_PASSWORD not in response.text


def test_registration_reports_missing_user_role_as_server_error(
    client: TestClient,
    db_session: Session,
    roles: dict[str, Role],
) -> None:
    db_session.delete(roles["USER"])
    db_session.flush()

    response = client.post(REGISTER_URL, json=_registration_payload())

    assert response.status_code == 500
    assert response.json() == {"detail": "系统角色配置缺失，请联系管理员"}
    assert "SQL" not in response.text


def test_login_success_returns_standard_token_response(
    client: TestClient,
    db_session: Session,
    roles: dict[str, Role],
    password_hash: str,
) -> None:
    user = _add_user(db_session, roles["USER"], "login_user", password_hash)

    response = client.post(
        LOGIN_URL,
        data={"username": "login_user", "password": TEST_PASSWORD},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 3600
    assert "password" not in body
    assert TEST_PASSWORD not in response.text
    assert password_hash not in response.text

    payload = decode_access_token(body["access_token"])
    assert payload["sub"] == str(user.id)
    assert set(payload) == {"sub", "iat", "exp"}


def test_login_failures_use_identical_response_without_account_enumeration(
    client: TestClient,
    db_session: Session,
    roles: dict[str, Role],
    password_hash: str,
) -> None:
    _add_user(db_session, roles["USER"], "active_user", password_hash)
    _add_user(
        db_session,
        roles["USER"],
        "disabled_user",
        password_hash,
        status=UserStatus.DISABLED.value,
    )
    attempts = [
        {"username": "active_user", "password": "wrong-password"},
        {"username": "missing_user", "password": TEST_PASSWORD},
        {"username": "disabled_user", "password": TEST_PASSWORD},
    ]

    responses = [client.post(LOGIN_URL, data=attempts[0])]
    responses.extend(client.post(LOGIN_URL, data=data) for data in attempts[1:])

    for response in responses:
        assert response.status_code == 401
        assert response.json() == {"detail": "用户名或密码错误"}
        assert response.headers["www-authenticate"] == "Bearer"
        assert TEST_PASSWORD not in response.text


def test_current_user_returns_database_backed_safe_profile(
    client: TestClient,
    db_session: Session,
    roles: dict[str, Role],
    password_hash: str,
) -> None:
    user = _add_user(db_session, roles["USER"], "current_user", password_hash)

    response = client.get(ME_URL, headers=_authorization(user.id))

    assert response.status_code == 200
    assert response.json()["id"] == user.id
    assert response.json()["role"]["code"] == "USER"
    assert "password_hash" not in response.json()
    assert password_hash not in response.text


def test_current_user_rejects_missing_token(client: TestClient) -> None:
    response = client.get(ME_URL)

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize(
    "token_case",
    [
        "expired",
        "tampered",
        "malformed",
        "missing_subject",
        "invalid_subject",
    ],
)
def test_current_user_converts_all_token_failures_to_401(
    token_case: str,
    client: TestClient,
    db_session: Session,
    roles: dict[str, Role],
    password_hash: str,
) -> None:
    user = _add_user(db_session, roles["USER"], "token_owner", password_hash)
    now = datetime.now(timezone.utc).replace(microsecond=0)
    issued_at = int(now.timestamp())
    expires_at = int((now + timedelta(minutes=30)).timestamp())

    if token_case == "expired":
        token = _raw_token(
            {"sub": str(user.id), "iat": issued_at - 120, "exp": issued_at - 1}
        )
    elif token_case == "tampered":
        valid_token = create_access_token(user.id)
        header, payload, signature = valid_token.split(".")
        replacement = "A" if signature[0] != "A" else "B"
        token = f"{header}.{payload}.{replacement}{signature[1:]}"
    elif token_case == "malformed":
        token = "not-a-valid-jwt"
    elif token_case == "missing_subject":
        token = _raw_token({"iat": issued_at, "exp": expires_at})
    else:
        token = _raw_token(
            {"sub": "not-a-number", "iat": issued_at, "exp": expires_at}
        )

    response = client.get(
        ME_URL,
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert response.json() == {"detail": "身份认证失败"}
    assert token not in response.text


def test_current_user_rejects_deleted_or_disabled_accounts(
    client: TestClient,
    db_session: Session,
    roles: dict[str, Role],
    password_hash: str,
) -> None:
    deleted_user = _add_user(
        db_session,
        roles["USER"],
        "deleted_token_owner",
        password_hash,
    )
    deleted_headers = _authorization(deleted_user.id)
    db_session.delete(deleted_user)
    db_session.flush()

    deleted_response = client.get(ME_URL, headers=deleted_headers)

    disabled_user = _add_user(
        db_session,
        roles["USER"],
        "disabled_token_owner",
        password_hash,
    )
    disabled_headers = _authorization(disabled_user.id)
    disabled_user.status = UserStatus.DISABLED.value
    db_session.flush()

    disabled_response = client.get(ME_URL, headers=disabled_headers)

    for response in (deleted_response, disabled_response):
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "Bearer"
        assert response.json() == {"detail": "身份认证失败"}


def test_admin_endpoint_uses_database_role_and_preserves_401_vs_403(
    client: TestClient,
    db_session: Session,
    roles: dict[str, Role],
    password_hash: str,
) -> None:
    admin = _add_user(db_session, roles["ADMIN"], "admin_user", password_hash)
    ordinary = _add_user(db_session, roles["USER"], "ordinary_user", password_hash)
    admin_url = "/api/v1/admin/dashboard"

    admin_response = client.get(admin_url, headers=_authorization(admin.id))
    user_response = client.get(
        f"{admin_url}?role=ADMIN&is_admin=true",
        headers=_authorization(ordinary.id),
    )
    anonymous_response = client.get(admin_url)
    invalid_response = client.get(
        admin_url,
        headers={"Authorization": "Bearer invalid-token"},
    )

    assert admin_response.status_code == 200
    assert admin_response.json()["message"] == "管理员权限验证通过"
    assert admin_response.json()["user"]["username"] == "admin_user"
    assert admin_response.json()["user"]["role"]["code"] == "ADMIN"
    assert user_response.status_code == 403
    assert anonymous_response.status_code == 401
    assert invalid_response.status_code == 401

