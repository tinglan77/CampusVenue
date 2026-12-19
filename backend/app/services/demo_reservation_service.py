from datetime import datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.password import get_password_hash
from app.core.timezone import campus_now
from app.models import (
    OCCUPYING_RESERVATION_STATUSES,
    Reservation,
    ReservationStatus,
    Role,
    User,
    Venue,
)
from app.services.demo_data_service import initialize_demo_data

DEMO_USERNAME = "demo_resident"
DEMO_RESERVATION_PURPOSE = "演示预约：校园开放日"


def initialize_demo_reservation(
    session: Session,
    password: str,
) -> dict[str, int | str]:
    if not password or len(password.encode("utf-8")) > 72:
        raise ValueError("演示用户密码必须为 1～72 UTF-8 字节")
    user_role = session.scalar(select(Role).where(Role.code == "USER"))
    if user_role is None:
        raise ValueError("请先执行 scripts/init_roles.py 初始化 USER 角色")

    user = session.scalar(select(User).where(User.username == DEMO_USERNAME))
    if user is None:
        user = User(
            username=DEMO_USERNAME,
            password_hash=get_password_hash(password),
            real_name="演示用户",
            role=user_role,
            status="ACTIVE",
        )
        session.add(user)
        session.flush()

    initialize_demo_data(session)
    venue = session.scalar(
        select(Venue).where(Venue.name == "演示：明德智慧教室")
    )
    if venue is None:
        raise ValueError("演示场地初始化失败")

    existing = session.scalar(
        select(Reservation.id).where(
            Reservation.user_id == user.id,
            Reservation.purpose == DEMO_RESERVATION_PURPOSE,
        )
    )
    if existing is not None:
        return {"created": 0, "venue_id": venue.id}

    target_day = campus_now().date() + timedelta(days=2)
    opening = datetime.combine(target_day, time(9, 0))
    closing = datetime.combine(target_day, time(10, 0))
    conflict = session.scalar(
        select(Reservation.id).where(
            Reservation.venue_id == venue.id,
            Reservation.status.in_(OCCUPYING_RESERVATION_STATUSES),
            Reservation.start_at < closing,
            Reservation.end_at > opening,
        )
    )
    if conflict is not None:
        raise ValueError("演示日期 09:00—10:00 已被占用，请稍后重试或清理测试预约")

    reservation = Reservation(
        user=user,
        venue=venue,
        start_at=opening,
        end_at=closing,
        people_count=10,
        purpose=DEMO_RESERVATION_PURPOSE,
        status=ReservationStatus.PENDING.value,
    )
    session.add(reservation)
    session.flush()
    return {"created": 1, "venue_id": venue.id}


def cleanup_demo_reservations(session: Session) -> int:
    user = session.scalar(select(User).where(User.username == DEMO_USERNAME))
    if user is None:
        return 0
    reservations = list(
        session.scalars(
            select(Reservation).where(
                Reservation.user_id == user.id,
                Reservation.purpose == DEMO_RESERVATION_PURPOSE,
            )
        )
    )
    for reservation in reservations:
        session.delete(reservation)
    session.flush()
    remaining = session.scalar(
        select(Reservation.id).where(Reservation.user_id == user.id).limit(1)
    )
    if remaining is None:
        session.delete(user)
    return len(reservations)

