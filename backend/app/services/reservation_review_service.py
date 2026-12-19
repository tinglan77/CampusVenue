from datetime import date, datetime

from sqlalchemy import case, func, or_, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.core.timezone import campus_day_bounds, campus_now, to_campus_naive
from app.models import (
    Reservation,
    ReservationStatus,
    User,
    Venue,
    VenueCategory,
    VenueFacility,
    VenueStatus,
)
from app.models.venue_category import CategoryStatus
from app.schemas.reservation import ReservationReject, ReservationReview
from app.schemas.venue import PageResponse
from app.services.reservation_service import (
    ReservationConflictError,
    ReservationPersistenceError,
    ReservationValidationError,
)
from app.services.resource_errors import ResourceNotFoundError

ADMIN_REVIEW_SORT_OPTIONS = {
    "pending_first": (
        case((Reservation.status == ReservationStatus.PENDING.value, 0), else_=1),
        Reservation.created_at.asc(),
    ),
    "created_at_desc": (Reservation.created_at.desc(),),
    "created_at_asc": (Reservation.created_at.asc(),),
    "start_at_asc": (Reservation.start_at.asc(),),
    "start_at_desc": (Reservation.start_at.desc(),),
}


def _admin_reservation_options():
    return (
        selectinload(Reservation.user),
        selectinload(Reservation.reviewer),
        selectinload(Reservation.venue).selectinload(Venue.category),
        selectinload(Reservation.venue)
        .selectinload(Venue.facility_links)
        .selectinload(VenueFacility.facility),
    )


def _reload_admin_reservation(
    session: Session,
    reservation_id: int,
) -> Reservation:
    session.expire_all()
    reservation = session.scalar(
        select(Reservation)
        .options(*_admin_reservation_options())
        .where(Reservation.id == reservation_id)
    )
    if reservation is None:
        raise ResourceNotFoundError("预约不存在")
    return reservation


def _normalize_now(now: datetime | None) -> datetime:
    if now is None:
        return campus_now().replace(tzinfo=None)
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now 必须包含时区信息")
    return to_campus_naive(now)


def list_admin_reservations(
    session: Session,
    *,
    page: int,
    page_size: int,
    status_filter: str | None = "PENDING",
    keyword: str | None = None,
    venue_id: int | None = None,
    category_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    sort_by: str = "pending_first",
) -> PageResponse:
    sort_clauses = ADMIN_REVIEW_SORT_OPTIONS.get(sort_by)
    if sort_clauses is None:
        raise ReservationValidationError("不支持的排序方式")
    if date_from is not None and date_to is not None and date_from > date_to:
        raise ReservationValidationError("日期范围起始值不能晚于结束值")

    filters = []
    normalized_status = (status_filter or "ALL").upper()
    if normalized_status != "ALL":
        try:
            parsed_status = ReservationStatus(normalized_status)
        except ValueError:
            raise ReservationValidationError("不支持的预约状态") from None
        filters.append(Reservation.status == parsed_status.value)

    if keyword and (normalized_keyword := keyword.strip()):
        filters.append(
            or_(
                User.username.contains(normalized_keyword, autoescape=True),
                User.real_name.contains(normalized_keyword, autoescape=True),
                User.student_no.contains(normalized_keyword, autoescape=True),
                Venue.name.contains(normalized_keyword, autoescape=True),
            )
        )
    if venue_id is not None:
        filters.append(Reservation.venue_id == venue_id)
    if category_id is not None:
        filters.append(Venue.category_id == category_id)
    if date_from is not None:
        range_start, _ = campus_day_bounds(date_from)
        filters.append(Reservation.start_at >= range_start)
    if date_to is not None:
        _, range_end = campus_day_bounds(date_to)
        filters.append(Reservation.start_at < range_end)

    joined = (
        select(Reservation)
        .join(User, User.id == Reservation.user_id)
        .join(Venue, Venue.id == Reservation.venue_id)
    )
    count_statement = (
        select(func.count())
        .select_from(Reservation)
        .join(User, User.id == Reservation.user_id)
        .join(Venue, Venue.id == Reservation.venue_id)
        .where(*filters)
    )
    total = session.scalar(count_statement) or 0
    items = list(
        session.scalars(
            joined.options(*_admin_reservation_options())
            .where(*filters)
            .order_by(*sort_clauses, Reservation.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    total_pages = (total + page_size - 1) // page_size if total else 0
    return PageResponse(
        items=items,
        page=page,
        page_size=page_size,
        total=total,
        total_pages=total_pages,
    )


def get_admin_reservation(
    session: Session,
    reservation_id: int,
) -> Reservation:
    reservation = session.scalar(
        select(Reservation)
        .options(*_admin_reservation_options())
        .where(Reservation.id == reservation_id)
    )
    if reservation is None:
        raise ResourceNotFoundError("预约不存在")
    return reservation


def _lock_reservation(
    session: Session,
    reservation_id: int,
) -> Reservation:
    reservation = session.scalar(
        select(Reservation)
        .where(Reservation.id == reservation_id)
        .with_for_update()
    )
    if reservation is None:
        session.rollback()
        raise ResourceNotFoundError("预约不存在")
    if reservation.status != ReservationStatus.PENDING.value:
        session.rollback()
        raise ReservationConflictError(
            "该预约已被其他操作处理，请刷新后查看最新状态"
        )
    return reservation


def _lock_venue_before_reservation(
    session: Session,
    reservation_id: int,
) -> tuple[Venue, Reservation]:
    """Acquire locks in the same venue-then-reservation order as creation."""
    venue_id = session.scalar(
        select(Reservation.venue_id).where(Reservation.id == reservation_id)
    )
    if venue_id is None:
        session.rollback()
        raise ResourceNotFoundError("预约不存在")

    venue = session.scalar(
        select(Venue)
        .where(Venue.id == venue_id)
        .with_for_update(read=True)
    )
    reservation = _lock_reservation(session, reservation_id)
    if venue is None:
        session.rollback()
        raise ReservationConflictError("预约场地不存在，不能批准")
    return venue, reservation


def _validate_approval_conditions(
    session: Session,
    venue: Venue,
    reservation: Reservation,
    now_naive: datetime,
) -> None:
    def reject(message: str) -> None:
        session.rollback()
        raise ReservationConflictError(message)

    if reservation.start_at <= now_naive:
        reject("预约已经开始，不能批准")
    if venue.status != VenueStatus.OPEN.value:
        reject("预约场地当前未开放，不能批准")
    category = session.scalar(
        select(VenueCategory)
        .where(VenueCategory.id == venue.category_id)
        .with_for_update(read=True)
    )
    if category is None or category.status != CategoryStatus.ACTIVE.value:
        reject("预约场地所属分类已停用，不能批准")
    if reservation.people_count > venue.capacity:
        reject("预约人数超过场地当前容量，不能批准")

    opening = datetime.combine(reservation.start_at.date(), venue.open_time)
    closing = datetime.combine(reservation.start_at.date(), venue.close_time)
    if (
        reservation.start_at < opening
        or reservation.end_at > closing
        or reservation.start_at.date() != reservation.end_at.date()
    ):
        reject("预约时间已不符合场地当前开放时段，不能批准")


def _conditional_review_update(
    session: Session,
    *,
    reservation_id: int,
    reviewer_id: int,
    new_status: ReservationStatus,
    reviewed_at: datetime,
    review_comment: str | None,
) -> None:
    result = session.execute(
        update(Reservation)
        .where(
            Reservation.id == reservation_id,
            Reservation.status == ReservationStatus.PENDING.value,
        )
        .values(
            status=new_status.value,
            reviewed_by=reviewer_id,
            reviewed_at=reviewed_at,
            review_comment=review_comment,
        )
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        session.rollback()
        raise ReservationConflictError(
            "该预约已被其他操作处理，请刷新后查看最新状态"
        )


def approve_reservation(
    session: Session,
    current_admin: User,
    reservation_id: int,
    payload: ReservationReview,
    *,
    now: datetime | None = None,
) -> Reservation:
    venue, reservation = _lock_venue_before_reservation(session, reservation_id)
    now_naive = _normalize_now(now)
    _validate_approval_conditions(session, venue, reservation, now_naive)
    try:
        _conditional_review_update(
            session,
            reservation_id=reservation.id,
            reviewer_id=current_admin.id,
            new_status=ReservationStatus.APPROVED,
            reviewed_at=now_naive,
            review_comment=payload.review_comment,
        )
        session.commit()
    except ReservationConflictError:
        raise
    except SQLAlchemyError:
        session.rollback()
        raise ReservationPersistenceError("批准预约失败，请稍后重试") from None
    return _reload_admin_reservation(session, reservation.id)


def reject_reservation(
    session: Session,
    current_admin: User,
    reservation_id: int,
    payload: ReservationReject,
    *,
    now: datetime | None = None,
) -> Reservation:
    reservation = _lock_reservation(session, reservation_id)
    now_naive = _normalize_now(now)
    try:
        _conditional_review_update(
            session,
            reservation_id=reservation.id,
            reviewer_id=current_admin.id,
            new_status=ReservationStatus.REJECTED,
            reviewed_at=now_naive,
            review_comment=payload.review_comment,
        )
        session.commit()
    except ReservationConflictError:
        raise
    except SQLAlchemyError:
        session.rollback()
        raise ReservationPersistenceError("拒绝预约失败，请稍后重试") from None
    return _reload_admin_reservation(session, reservation.id)


def complete_reservation(
    session: Session,
    reservation_id: int,
    *,
    now: datetime | None = None,
) -> Reservation:
    reservation = session.scalar(
        select(Reservation)
        .where(Reservation.id == reservation_id)
        .with_for_update()
    )
    if reservation is None:
        session.rollback()
        raise ResourceNotFoundError("预约不存在")
    if reservation.status != ReservationStatus.APPROVED.value:
        session.rollback()
        raise ReservationConflictError("只有已批准预约可以标记为已完成")
    if reservation.end_at > _normalize_now(now):
        session.rollback()
        raise ReservationConflictError("预约尚未结束，不能提前完成")

    try:
        result = session.execute(
            update(Reservation)
            .where(
                Reservation.id == reservation.id,
                Reservation.status == ReservationStatus.APPROVED.value,
            )
            .values(status=ReservationStatus.COMPLETED.value)
            .execution_options(synchronize_session=False)
        )
        if result.rowcount != 1:
            session.rollback()
            raise ReservationConflictError(
                "该预约已被其他操作处理，请刷新后查看最新状态"
            )
        session.commit()
    except ReservationConflictError:
        raise
    except SQLAlchemyError:
        session.rollback()
        raise ReservationPersistenceError("完成预约失败，请稍后重试") from None
    return _reload_admin_reservation(session, reservation.id)

