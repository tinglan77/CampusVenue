from pathlib import Path
import os
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy.exc import SQLAlchemyError

from app.db.session import SessionLocal
from app.services.demo_reservation_service import (
    cleanup_demo_reservations,
    initialize_demo_reservation,
)


def main() -> int:
    action = sys.argv[1] if len(sys.argv) == 2 else "init"
    if action not in {"init", "cleanup"}:
        print("用法：python scripts/init_demo_reservations.py [init|cleanup]")
        return 2
    try:
        with SessionLocal() as session:
            if action == "cleanup":
                removed = cleanup_demo_reservations(session)
                session.commit()
                print(f"已清理演示预约 {removed} 条")
            else:
                password = os.getenv("DEMO_USER_PASSWORD", "")
                result = initialize_demo_reservation(session, password)
                session.commit()
                print(
                    f"演示预约新增 {result['created']} 条；演示用户 demo_resident；"
                    f"场地 ID {result['venue_id']}"
                )
    except (SQLAlchemyError, ValueError) as error:
        print(f"演示预约操作失败：{error if isinstance(error, ValueError) else type(error).__name__}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

