"""Prepare and clean the isolated accounts used by the browser E2E test."""

import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
os.environ["DB_NAME"] = "campus_venue_test"

from sqlalchemy import delete, select

from app.core.password import get_password_hash
from app.db.session import SessionLocal
from app.models import (
    AgentConversation,
    Facility,
    Notice,
    Reservation,
    Review,
    Role,
    User,
    Venue,
    VenueCategory,
    VenueFacility,
)
from app.services.role_seed import initialize_roles

E2E_STUDENT_USERNAME = "e2e_student"
E2E_SECOND_USERNAME = "e2e_second_student"
E2E_ADMIN_USERNAME = "e2e_admin"
E2E_ADMIN_PASSWORD = "E2E-Only-Admin-Password-2026!"
E2E_SECOND_PASSWORD = "E2E-Second-User-Password-2026!"
E2E_USERNAMES = (
    E2E_STUDENT_USERNAME,
    E2E_SECOND_USERNAME,
    E2E_ADMIN_USERNAME,
)
E2E_CATEGORY_NAME = "E2E分类"
E2E_AI_CATEGORY_NAME = "E2E教室"
E2E_FACILITY_NAME = "E2E投影仪"
E2E_VENUE_PREFIX = "E2E 场地"
E2E_COMPLETION_PURPOSE = "E2E 完成评价流程"


def _assert_test_database(session) -> None:
    if session.get_bind().url.database != "campus_venue_test":
        raise RuntimeError("E2E support refuses to modify a non-test database")


def _delete_e2e_users() -> None:
    with SessionLocal() as session:
        _assert_test_database(session)
        session.execute(delete(User).where(User.username.in_(E2E_USERNAMES)))
        session.commit()


def _delete_e2e_resources() -> None:
    with SessionLocal() as session:
        _assert_test_database(session)
        user_ids = list(
            session.scalars(
                select(User.id).where(User.username.in_(E2E_USERNAMES))
            )
        )
        venue_ids = list(
            session.scalars(
                select(Venue.id).where(Venue.name.like(f"{E2E_VENUE_PREFIX}%"))
            )
        )
        reservation_ids = list(
            session.scalars(
                select(Reservation.id).where(
                    (Reservation.user_id.in_(user_ids))
                    | (Reservation.venue_id.in_(venue_ids))
                )
            )
        )
        if reservation_ids:
            session.execute(
                delete(Review).where(Review.reservation_id.in_(reservation_ids))
            )
            session.execute(
                delete(Reservation).where(
                    Reservation.id.in_(reservation_ids)
                )
            )
        session.execute(
            delete(Notice).where(
                (Notice.created_by.in_(user_ids))
                | (Notice.title.like("E2E%"))
            )
        )
        session.execute(
            delete(AgentConversation).where(AgentConversation.user_id.in_(user_ids))
        )
        if venue_ids:
            session.execute(
                delete(VenueFacility).where(VenueFacility.venue_id.in_(venue_ids))
            )
            session.execute(delete(Venue).where(Venue.id.in_(venue_ids)))
        session.execute(delete(Facility).where(Facility.name == E2E_FACILITY_NAME))
        session.execute(
            delete(VenueCategory).where(
                VenueCategory.name.in_((E2E_CATEGORY_NAME, E2E_AI_CATEGORY_NAME))
            )
        )
        session.commit()


def setup() -> None:
    with SessionLocal() as session:
        _assert_test_database(session)
        initialize_roles(session)
        session.commit()
        admin_role = session.scalar(select(Role).where(Role.code == "ADMIN"))
        user_role = session.scalar(select(Role).where(Role.code == "USER"))
        if admin_role is None or user_role is None:
            raise RuntimeError("Role initialization failed")

        _delete_e2e_resources()
        _delete_e2e_users()
        session.add(
            User(
                username=E2E_ADMIN_USERNAME,
                password_hash=get_password_hash(E2E_ADMIN_PASSWORD),
                real_name="E2E 管理员",
                role_id=admin_role.id,
                status="ACTIVE",
            )
        )
        session.commit()
        session.add(
            User(
                username=E2E_SECOND_USERNAME,
                password_hash=get_password_hash(E2E_SECOND_PASSWORD),
                real_name="E2E 用户 B",
                role_id=user_role.id,
                status="ACTIVE",
            )
        )
        session.commit()


def cleanup() -> None:
    _delete_e2e_resources()
    _delete_e2e_users()


def make_approved_reservation_past() -> int:
    from datetime import timedelta

    from app.core.timezone import campus_now

    with SessionLocal() as session:
        _assert_test_database(session)
        user_id = session.scalar(
            select(User.id).where(User.username == E2E_STUDENT_USERNAME)
        )
        reservation = session.scalar(
            select(Reservation)
            .where(
                Reservation.user_id == user_id,
                Reservation.purpose == E2E_COMPLETION_PURPOSE,
                Reservation.status == "APPROVED",
            )
            .order_by(Reservation.id.desc())
        )
        if reservation is None:
            raise RuntimeError("Approved E2E completion reservation not found")
        now = campus_now().replace(microsecond=0, tzinfo=None)
        reservation.start_at = now - timedelta(hours=2)
        reservation.end_at = now - timedelta(hours=1)
        session.commit()
        return reservation.id


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) == 2 else ""
    if action == "setup":
        setup()
    elif action == "cleanup":
        cleanup()
    elif action == "make-approved-past":
        print(make_approved_reservation_past())
    else:
        raise SystemExit(
            "Usage: e2e_support.py setup|cleanup|make-approved-past"
        )

