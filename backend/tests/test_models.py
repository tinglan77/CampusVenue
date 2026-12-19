from sqlalchemy import CheckConstraint, UniqueConstraint

from app.db.base import Base
from app.models import Role, User


def test_models_register_expected_tables_and_columns() -> None:
    assert {"roles", "users"}.issubset(Base.metadata.tables)
    assert set(Role.__table__.columns.keys()) == {
        "id",
        "name",
        "code",
        "created_at",
    }
    assert set(User.__table__.columns.keys()) == {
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
    }


def test_models_define_required_naming_and_relationship() -> None:
    role_constraints = Role.__table__.constraints
    user_constraints = User.__table__.constraints

    assert any(
        isinstance(constraint, UniqueConstraint)
        and constraint.name == "uq_roles_code"
        for constraint in role_constraints
    )
    assert any(
        isinstance(constraint, UniqueConstraint)
        and constraint.name == "uq_users_username"
        for constraint in user_constraints
    )
    assert any(
        isinstance(constraint, CheckConstraint)
        and constraint.name == "ck_users_status_valid"
        for constraint in user_constraints
    )
    assert any(
        constraint.name == "fk_users_role_id_roles"
        for constraint in user_constraints
    )

    assert Role.users.property.mapper.class_ is User
    assert User.role.property.mapper.class_ is Role
    assert Role.users.property.back_populates == "role"
    assert User.role.property.back_populates == "users"


def test_password_is_only_represented_by_password_hash_column() -> None:
    assert "password_hash" in User.__table__.columns
    assert "password" not in User.__table__.columns
    assert User.__table__.c.password_hash.nullable is False

