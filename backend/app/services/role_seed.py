from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.role import Role

DEFAULT_ROLES: tuple[tuple[str, str], ...] = (
    ("USER", "普通用户"),
    ("ADMIN", "管理员"),
)


def initialize_roles(
    session: Session,
    roles: Sequence[tuple[str, str]] = DEFAULT_ROLES,
) -> list[str]:
    """Insert missing roles and return the codes created in this call."""
    codes = [code for code, _ in roles]
    existing_codes = set(
        session.scalars(select(Role.code).where(Role.code.in_(codes))).all()
    )
    created_codes: list[str] = []

    for code, name in roles:
        if code in existing_codes:
            continue
        session.add(Role(code=code, name=name))
        created_codes.append(code)

    session.flush()
    return created_codes

