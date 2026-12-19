from pathlib import Path

import pytest
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import engine
from app.models import Role, User
from app.models.user import UserStatus
from app.services.role_seed import initialize_roles

pytestmark = pytest.mark.mysql

BACKEND_DIR = Path(__file__).resolve().parents[2]


def test_database_is_at_alembic_head_and_has_only_stage_tables() -> None:
    alembic_config = Config(str(BACKEND_DIR / "alembic.ini"))
    expected_heads = set(ScriptDirectory.from_config(alembic_config).get_heads())

    with engine.connect() as connection:
        current_database = connection.scalar(text("SELECT DATABASE()"))
        current_heads = set(
            MigrationContext.configure(connection).get_current_heads()
        )
        tables = set(inspect(connection).get_table_names())

    assert current_database == "campus_venue_test"
    assert current_heads == expected_heads
    assert {"alembic_version", "roles", "users"}.issubset(tables)


def test_mysql_contains_expected_columns_constraints_and_indexes() -> None:
    inspector = inspect(engine)

    role_columns = {column["name"]: column for column in inspector.get_columns("roles")}
    user_columns = {column["name"]: column for column in inspector.get_columns("users")}

    assert list(role_columns) == ["id", "name", "code", "created_at"]
    assert list(user_columns) == [
        "id",
        "username",
        "password_hash",
        "real_name",
        "student_no",
        "email",
        "phone",
        "role_id",
        "status",
        "created_at",
        "updated_at",
    ]
    assert user_columns["password_hash"]["nullable"] is False
    assert user_columns["role_id"]["nullable"] is False
    assert set(inspector.get_pk_constraint("roles")["constrained_columns"]) == {"id"}
    assert set(inspector.get_pk_constraint("users")["constrained_columns"]) == {"id"}
    assert inspector.get_unique_constraints("roles")[0]["column_names"] == ["code"]
    assert inspector.get_unique_constraints("users")[0]["column_names"] == ["username"]
    assert inspector.get_foreign_keys("users")[0]["referred_table"] == "roles"
    assert inspector.get_foreign_keys("users")[0]["options"]["ondelete"] == "RESTRICT"
    assert any(index["column_names"] == ["role_id"] for index in inspector.get_indexes("users"))


def test_primary_key_foreign_key_and_role_relationship(db_session: Session) -> None:
    role = Role(code="IT_ROLE", name="集成测试角色")
    db_session.add(role)
    db_session.flush()

    user = User(
        username="it_user",
        password_hash="test-only-hash",
        role=role,
    )
    db_session.add(user)
    db_session.flush()

    assert role.id > 0
    assert user.id > 0
    assert user.role_id == role.id
    assert user.status == UserStatus.ACTIVE.value

    db_session.expire(role, ["users"])
    assert user in role.users

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                User(
                    username="it_missing_role",
                    password_hash="test-only-hash",
                    role_id=2_147_483_647,
                )
            )
            db_session.flush()


def test_username_and_role_code_unique_constraints_are_enforced(
    db_session: Session,
) -> None:
    role = Role(code="IT_UNIQUE", name="唯一约束角色")
    db_session.add(role)
    db_session.flush()
    db_session.add(
        User(
            username="it_duplicate_username",
            password_hash="test-only-hash",
            role=role,
        )
    )
    db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                User(
                    username="it_duplicate_username",
                    password_hash="another-test-only-hash",
                    role=role,
                )
            )
            db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(Role(code="IT_UNIQUE", name="重复编码角色"))
            db_session.flush()


def test_role_initialization_is_idempotent(db_session: Session) -> None:
    test_roles = (("IT_USER", "测试用户"), ("IT_ADMIN", "测试管理员"))

    first_created = initialize_roles(db_session, test_roles)
    second_created = initialize_roles(db_session, test_roles)
    role_count = db_session.scalar(
        select(func.count()).select_from(Role).where(
            Role.code.in_([code for code, _ in test_roles])
        )
    )

    assert first_created == ["IT_USER", "IT_ADMIN"]
    assert second_created == []
    assert role_count == 2


def test_mysql_declares_expected_engine_and_checkout_collation() -> None:
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT TABLE_NAME, ENGINE, TABLE_COLLATION "
                "FROM information_schema.TABLES "
                "WHERE TABLE_SCHEMA = DATABASE() "
                "AND TABLE_NAME IN ('roles', 'users')"
            )
        ).mappings()
        table_options = {row["TABLE_NAME"]: row for row in rows}

    for table_name in ("roles", "users"):
        assert table_options[table_name]["ENGINE"] == "InnoDB"
        assert table_options[table_name]["TABLE_COLLATION"] == "utf8mb4_unicode_ci"

