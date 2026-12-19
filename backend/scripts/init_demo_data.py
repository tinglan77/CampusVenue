from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy.exc import SQLAlchemyError

from app.db.session import SessionLocal
from app.services.demo_data_service import (
    cleanup_demo_data,
    initialize_demo_data,
)


def main() -> int:
    action = sys.argv[1] if len(sys.argv) == 2 else "init"
    if action not in {"init", "cleanup"}:
        print("用法：python scripts/init_demo_data.py [init|cleanup]")
        return 2

    try:
        with SessionLocal() as session:
            if action == "cleanup":
                result = cleanup_demo_data(session)
                print(
                    "已清理演示数据："
                    f"场地 {result['venues']}，分类 {result['categories']}，"
                    f"设施 {result['facilities']}"
                )
            else:
                result = initialize_demo_data(session)
                session.commit()
                print(
                    "演示数据已就绪："
                    f"场地新增 {result['venues_created']}，"
                    f"关联新增 {result['links_created']}"
                )
    except SQLAlchemyError as error:
        print(f"演示数据操作失败：{type(error).__name__}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

