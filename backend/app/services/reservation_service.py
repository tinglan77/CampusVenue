from datetime import date, datetime

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.core.timezone import campus_day_bounds, campus_now, to_campus_naive
from app.models import (
    OCCUPYING_RESERVATION_STATUSES,
    Reservation,
    ReservationStatus,
    User,
    Venue,
    VenueCategory,
    VenueStatus,
)
from app.models.venue_category import CategoryStatus
from app.schemas.reservation import (
    AvailabilityInterval,
    ReservationCancel,
    ReservationCreate,
)
from app.schemas.venue import PageResponse
from app.services.resource_errors import (
    InvalidResourceOperationError,
    ResourceInUseError,
    ResourceNotFoundError,
    ResourcePersistenceError,
    page_result,
)

RESERVATION_SORT_OPTIONS = {
    "created_at_desc": (Reservation.created_at.desc(),),
    "created_at_asc": (Reservation.created_at.asc(),),
    "start_at_asc": (Reservation.start_at.asc(),),
    "start_at_desc": (Reservation.start_at.desc(),),
}


class ReservationValidationError(InvalidResourceOperationError):
    pass


class ReservationConflictError(ResourceInUseError):
    pass


class VenueUnavailableError(ResourceInUseError):
    pass


class ReservationPersistenceError(ResourcePersistenceError):
    pass


def _reservation_options():
    return (
        selectinload(Reservation.venue).selectinload(Venue.category),
        selectinload(Reservation.review),
    )


def _reload_reservation(session: Session, reservation_id: int) -> Reservation:
    session.expire_all()
    reservation = session.scalar(
        select(Reservation)
        .options(*_reservation_options())
        .where(Reservation.id == reservation_id)
    )
    if reservation is None:
        raise ResourceNotFoundError("预约不存在")
    return reservation


def _campus_now_naive(now: datetime | None) -> datetime:
    if now is None:
        return campus_now().replace(tzinfo=None)
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now 必须包含时区信息")
    return to_campus_naive(now)


def _validate_venue_for_booking(
    session: Session,
    venue: Venue,
) -> None:
    if venue.status != VenueStatus.OPEN.value:
        session.rollback()
        raise VenueUnavailableError("场地当前未开放，不能预约")

    category = session.scalar(
        select(VenueCategory)
        .where(VenueCategory.id == venue.category_id)
        .with_for_update(read=True)
    )
    if category is None or category.status != CategoryStatus.ACTIVE.value:
        session.rollback()
        raise VenueUnavailableError("场地所属分类已停用，不能预约")


def _validate_booking_rules(
    session: Session,
    venue: Venue,
    payload: ReservationCreate,
    now_naive: datetime,
) -> tuple[datetime, datetime]:
    start_at = to_campus_naive(payload.start_at)
    end_at = to_campus_naive(payload.end_at)

    def reject(message: str) -> None:
        session.rollback()
        raise ReservationValidationError(message)

    if start_at <= now_naive:
        reject("预约开始时间必须晚于当前时间")
    if start_at.date() != end_at.date():
        reject("不支持跨天预约")
    if payload.people_count > venue.capacity:
        reject("预约人数不能超过场地容量")

    opening = datetime.combine(start_at.date(), venue.open_time)
    closing = datetime.combine(start_at.date(), venue.close_time)
    if start_at < opening or end_at > closing:
        reject("预约时间必须完全位于场地开放时段内")
    return start_at, end_at


def create_reservation(
    session: Session,
    current_user: User,
    venue_id: int,
    payload: ReservationCreate,
    *,
    now: datetime | None = None,
    commit: bool = True,
) -> Reservation:
    """Lock the venue row, check overlaps with current reads, then insert."""
    venue = session.scalar(
        select(Venue).where(Venue.id == venue_id).with_for_update()
    )
    if venue is None:
        session.rollback()
        raise ResourceNotFoundError("场地不存在")

    try:
        _validate_venue_for_booking(session, venue)
        start_at, end_at = _validate_booking_rules(
            session,
            venue,
            payload,
            _campus_now_naive(now),
        )

        conflicting_id = session.scalar(
            select(Reservation.id)
            .where(
                Reservation.venue_id == venue.id,
                Reservation.status.in_(OCCUPYING_RESERVATION_STATUSES),
                Reservation.start_at < end_at,
                Reservation.end_at > start_at,
            )
            .with_for_update()
            .limit(1)
        )
        if conflicting_id is not None:
            session.rollback()
            raise ReservationConflictError("该场地在所选时段已被预约，请重新选择")

        reservation = Reservation(
            user=current_user,
            venue=venue,
            start_at=start_at,
            end_at=end_at,
            people_count=payload.people_count,
            purpose=payload.purpose,
            status=ReservationStatus.PENDING.value,
        )
        session.add(reservation)
        if commit:
            session.commit()
        else:
            session.flush()
        reservation_id = reservation.id
    except (ReservationValidationError, VenueUnavailableError, ResourceNotFoundError):
        raise
    except ReservationConflictError:
        raise
    except IntegrityError:
        session.rollback()
        raise ReservationValidationError("预约数据不符合数据库约束") from None
    except SQLAlchemyError:
        session.rollback()
        raise ReservationPersistenceError("提交预约失败，请稍后重试") from None

    return _reload_reservation(session, reservation_id)


def list_user_reservations(
    session: Session,
    user_id: int,
    *,
    page: int,
    page_size: int,
    status: ReservationStatus | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    sort_by: str = "created_at_desc",
) -> PageResponse:
    if date_from is not None and date_to is not None and date_from > date_to:
        raise ReservationValidationError("日期范围起始值不能晚于结束值")
    sort_clauses = RESERVATION_SORT_OPTIONS.get(sort_by)
    if sort_clauses is None:
        raise ReservationValidationError("不支持的排序方式")

    filters = [Reservation.user_id == user_id]
    if status is not None:
        filters.append(Reservation.status == status.value)
    if date_from is not None:
        range_start, _ = campus_day_bounds(date_from)
        filters.append(Reservation.start_at >= range_start)
    if date_to is not None:
        _, range_end = campus_day_bounds(date_to)
        filters.append(Reservation.start_at < range_end)

    total = session.scalar(
        select(func.count()).select_from(Reservation).where(*filters)
    ) or 0
    items = list(
        session.scalars(
            select(Reservation)
            .options(*_reservation_options())
            .where(*filters)
            .order_by(*sort_clauses, Reservation.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    result = page_result(items, page, page_size, total)
    return PageResponse(
        items=result.items,
        page=result.page,
        page_size=result.page_size,
        total=result.total,
        total_pages=result.total_pages,
    )


def get_user_reservation(
    session: Session,
    user_id: int,
    reservation_id: int,
) -> Reservation:
    reservation = session.scalar(
        select(Reservation)
        .options(*_reservation_options())
        .where(
            Reservation.id == reservation_id,
            Reservation.user_id == user_id,
        )
    )
    if reservation is None:
        raise ResourceNotFoundError("预约不存在")
    return reservation


def cancel_reservation(
    session: Session,
    user_id: int,
    reservation_id: int,
    payload: ReservationCancel,
    *,
    now: datetime | None = None,
) -> Reservation:
    reservation = session.scalar(
        select(Reservation)
        .where(
            Reservation.id == reservation_id,
            Reservation.user_id == user_id,
        )
        .with_for_update()
    )
    if reservation is None:
        session.rollback()
        raise ResourceNotFoundError("预约不存在")

    cancellable = {
        ReservationStatus.PENDING.value,
        ReservationStatus.APPROVED.value,
    }
    if (
        reservation.status not in cancellable
        or reservation.start_at <= _campus_now_naive(now)
    ):
        session.rollback()
        raise ReservationConflictError("当前预约不可取消")

    reservation.status = ReservationStatus.CANCELLED.value
    reservation.cancel_reason = payload.cancel_reason
    try:
        session.commit()
    except SQLAlchemyError:
        session.rollback()
        raise ReservationPersistenceError("取消预约失败，请稍后重试") from None
    return _reload_reservation(session, reservation.id)


def _merge_intervals(
    intervals: list[tuple[datetime, datetime]],
) -> list[tuple[datetime, datetime]]:
    merged: list[tuple[datetime, datetime]] = []
    for start_at, end_at in sorted(intervals):
        if end_at <= start_at:
            continue
        if merged and start_at <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end_at))
        else:
            merged.append((start_at, end_at))
    return merged


def get_venue_availability(
    session: Session,
    venue_id: int,
    target_date: date,
    *,
    now: datetime | None = None,
) -> dict:
    venue = session.get(Venue, venue_id)
    if venue is None:
        raise ResourceNotFoundError("场地不存在")
    category = session.get(VenueCategory, venue.category_id)
    if (
        venue.status != VenueStatus.OPEN.value
        or category is None
        or category.status != CategoryStatus.ACTIVE.value
    ):
        raise VenueUnavailableError("场地当前不可预约")

    now_naive = _campus_now_naive(now)
    if target_date < now_naive.date():
        raise ReservationValidationError("不能查询过去日期的可用时段")

    day_start, day_end = campus_day_bounds(target_date)
    opening = datetime.combine(target_date, venue.open_time)
    closing = datetime.combine(target_date, venue.close_time)
    effective_start = max(opening, now_naive) if target_date == now_naive.date() else opening

    reservations = list(
        session.scalars(
            select(Reservation)
            .where(
                Reservation.venue_id == venue.id,
                Reservation.status.in_(OCCUPYING_RESERVATION_STATUSES),
                Reservation.start_at < min(day_end, closing),
                Reservation.end_at > max(day_start, opening),
            )
            .order_by(Reservation.start_at.asc(), Reservation.end_at.asc())
        )
    )
    occupied = _merge_intervals(
        [(item.start_at, item.end_at) for item in reservations]
    )

    available: list[tuple[datetime, datetime]] = []
    cursor = effective_start
    for busy_start, busy_end in occupied:
        if busy_end <= cursor:
            continue
        if busy_start >= closing:
            break
        if busy_start > cursor:
            available.append((cursor, min(busy_start, closing)))
        cursor = max(cursor, busy_end)
        if cursor >= closing:
            break
    if cursor < closing:
        available.append((cursor, closing))

    return {
        "venue_id": venue.id,
        "date": target_date,
        "open_time": venue.open_time,
        "close_time": venue.close_time,
        "occupied": [
            AvailabilityInterval(start_at=start, end_at=end)
            for start, end in occupied
        ],
        "available": [
            AvailabilityInterval(start_at=start, end_at=end)
            for start, end in available
        ],
    }

