from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy.exc import SQLAlchemyError

from app.db.session import SessionLocal
from app.services.role_seed import initialize_roles


def main() -> int:
    try:
        with SessionLocal() as session:
            created_codes = initialize_roles(session)
            session.commit()
    except SQLAlchemyError as exc:
        print(f"角色初始化失败：{type(exc).__name__}。请检查数据库服务、配置和迁移状态。")
        return 1

    if created_codes:
        print(f"已创建角色：{', '.join(created_codes)}")
    else:
        print("角色已存在，无需重复创建。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

