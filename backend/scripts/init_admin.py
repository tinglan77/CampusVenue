"""Safely create the first administrator without storing a password in code."""

from __future__ import annotations

import os
from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.core.password import get_password_hash
from app.db.session import SessionLocal
from app.models import Role, User
from app.models.user import UserStatus


def initialize_admin(
    session: Session,
    username: str,
    password: str,
    real_name: str | None = None,
) -> User:
    username = username.strip()
    if len(username) < 3 or len(username) > 50 or any(char.isspace() for char in username):
        raise ValueError("管理员用户名必须是 3～50 个非空白字符")
    if len(password) < 8:
        raise ValueError("管理员密码至少需要 8 个字符")
    admin_role = session.scalar(select(Role).where(Role.code == "ADMIN"))
    if admin_role is None:
        raise ValueError("请先运行 scripts/init_roles.py 初始化 ADMIN 角色")

    existing = session.scalar(
        select(User)
        .options(selectinload(User.role))
        .where(User.username == username)
    )
    if existing is not None:
        if existing.role.code != "ADMIN":
            raise ValueError("该用户名已属于普通用户，拒绝自动提升权限")
        return existing

    user = User(
        username=username,
        password_hash=get_password_hash(password),
        real_name=(real_name or "").strip() or None,
        role=admin_role,
        status=UserStatus.ACTIVE.value,
    )
    session.add(user)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise RuntimeError("管理员创建时发生唯一约束冲突") from None
    return user


def main() -> int:
    username = os.getenv("INITIAL_ADMIN_USERNAME", "")
    password = os.getenv("INITIAL_ADMIN_PASSWORD", "")
    real_name = os.getenv("INITIAL_ADMIN_REAL_NAME")
    if not username or not password:
        print(
            "请通过 INITIAL_ADMIN_USERNAME 和 INITIAL_ADMIN_PASSWORD 环境变量提供初始化信息。"
        )
        return 2
    try:
        with SessionLocal() as session:
            user = initialize_admin(session, username, password, real_name)
            print(f"管理员已就绪：{user.username}（ID {user.id}）")
    except (ValueError, RuntimeError, SQLAlchemyError) as error:
        print(f"管理员初始化失败：{error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

