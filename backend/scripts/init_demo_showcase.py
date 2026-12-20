from pathlib import Path
import os
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy.exc import SQLAlchemyError

from app.db.session import SessionLocal
from app.services.demo_showcase_service import (
    cleanup_demo_showcase,
    initialize_demo_showcase,
)


def main() -> int:
    action = sys.argv[1] if len(sys.argv) == 2 else "init"
    if action not in {"init", "cleanup"}:
        print("用法：python scripts/init_demo_showcase.py [init|cleanup]")
        return 2

    try:
        with SessionLocal() as session:
            try:
                if action == "cleanup":
                    result = cleanup_demo_showcase(session)
                    session.commit()
                    print(
                        "已清理完整演示数据："
                        f"预约 {result['reservations']} 条，评价 {result['reviews']} 条，"
                        f"公告 {result['notices']} 条，对话 {result['conversations']} 条，"
                        f"演示用户 {result['users']} 个。"
                    )
                    return 0

                password = os.getenv("DEMO_USER_PASSWORD", "")
                if not password:
                    print(
                        "请通过 DEMO_USER_PASSWORD 环境变量提供演示用户密码，"
                        "至少 8 个 UTF-8 字节。"
                    )
                    return 2

                result = initialize_demo_showcase(session, password)
                session.commit()
            except ValueError as error:
                session.rollback()
                print(f"完整演示数据初始化失败：{error}")
                return 1
    except SQLAlchemyError as error:
        print(
            f"完整演示数据初始化失败：{type(error).__name__}。"
            "请检查数据库迁移、连接和约束状态。"
        )
        return 1

    print(
        "完整演示数据已就绪："
        f"场地新增 {result['venues_created']}，"
        f"用户新增 {result['users_created']}，"
        f"预约新增 {result['reservations_created']}，"
        f"评价新增 {result['reviews_created']}，"
        f"公告新增 {result['notices_created']}，"
        f"助手对话新增 {result['conversations_created']}。"
    )
    print(
        "可用普通演示账号：demo_resident、demo_student、demo_teacher、demo_club；"
        "密码为你本次设置的 DEMO_USER_PASSWORD。demo_disabled 用于展示停用状态。"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
