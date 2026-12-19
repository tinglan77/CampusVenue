from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.models import Reservation, Review, Venue
from app.models.venue_category import CategoryStatus
from app.schemas.review import ReviewCreate, ReviewUpdate
from app.schemas.venue import PageResponse
from app.services.reservation_service import (
    ReservationConflictError,
    ReservationPersistenceError,
)
from app.services.resource_errors import ResourceNotFoundError


def create_review(
    session: Session,
    user_id: int,
    reservation_id: int,
    payload: ReviewCreate,
) -> Review:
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
    if reservation.status != "COMPLETED":
        session.rollback()
        raise ReservationConflictError("只有已完成的预约可以评价")
    existing = session.scalar(
        select(Review.id).where(Review.reservation_id == reservation.id)
    )
    if existing is not None:
        session.rollback()
        raise ReservationConflictError("该预约已经评价，不能重复评价")

    review = Review(
        reservation_id=reservation.id,
        rating=payload.rating,
        content=payload.content,
    )
    session.add(review)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise ReservationConflictError("该预约已经评价，不能重复评价") from None
    except SQLAlchemyError:
        session.rollback()
        raise ReservationPersistenceError("提交评价失败") from None
    return _get_review(session, review.id)


def _review_options():
    return (
        selectinload(Review.reservation)
        .selectinload(Reservation.venue)
        .selectinload(Venue.category),
    )


def _get_review(session: Session, review_id: int) -> Review:
    session.expire_all()
    review = session.scalar(
        select(Review).options(*_review_options()).where(Review.id == review_id)
    )
    if review is None:
        raise ResourceNotFoundError("评价不存在")
    return review


def update_review(
    session: Session,
    user_id: int,
    review_id: int,
    payload: ReviewUpdate,
) -> Review:
    review = session.scalar(
        select(Review)
        .join(Reservation, Reservation.id == Review.reservation_id)
        .where(
            Review.id == review_id,
            Reservation.user_id == user_id,
        )
        .with_for_update()
    )
    if review is None:
        session.rollback()
        raise ResourceNotFoundError("评价不存在")
    changes = payload.model_dump(exclude_unset=True)
    if "rating" in changes:
        review.rating = changes["rating"]
    if "content" in changes:
        review.content = changes["content"]
    try:
        session.commit()
    except SQLAlchemyError:
        session.rollback()
        raise ReservationPersistenceError("修改评价失败") from None
    return _get_review(session, review.id)


def get_venue_reviews(
    session: Session,
    venue_id: int,
    *,
    page: int,
    page_size: int,
) -> tuple[int, float | None, int, PageResponse]:
    venue = session.get(Venue, venue_id)
    if (
        venue is None
        or venue.status != "OPEN"
        or venue.category.status != CategoryStatus.ACTIVE.value
    ):
        raise ResourceNotFoundError("场地不存在或暂不开放")
    aggregate = session.execute(
        select(func.count(Review.id), func.avg(Review.rating))
        .join(Reservation, Reservation.id == Review.reservation_id)
        .where(Reservation.venue_id == venue_id)
    ).one()
    review_count = int(aggregate[0] or 0)
    average_rating = round(float(aggregate[1]), 2) if aggregate[1] is not None else None
    items = list(
        session.scalars(
            select(Review)
            .join(Reservation, Reservation.id == Review.reservation_id)
            .where(Reservation.venue_id == venue_id)
            .order_by(Review.created_at.desc(), Review.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    total_pages = (review_count + page_size - 1) // page_size if review_count else 0
    result = PageResponse(
        items=items,
        page=page,
        page_size=page_size,
        total=review_count,
        total_pages=total_pages,
    )
    return venue_id, average_rating, review_count, result


def venue_rating_summaries(
    session: Session,
    venue_ids: list[int],
) -> dict[int, tuple[float | None, int]]:
    if not venue_ids:
        return {}
    rows = session.execute(
        select(
            Reservation.venue_id,
            func.avg(Review.rating),
            func.count(Review.id),
        )
        .join(Review, Review.reservation_id == Reservation.id)
        .where(Reservation.venue_id.in_(venue_ids))
        .group_by(Reservation.venue_id)
    )
    return {
        venue_id: (
            round(float(average), 2) if average is not None else None,
            int(count),
        )
        for venue_id, average, count in rows
    }


def list_my_reviews(
    session: Session,
    user_id: int,
    *,
    page: int,
    page_size: int,
) -> PageResponse:
    total = session.scalar(
        select(func.count())
        .select_from(Review)
        .join(Reservation, Reservation.id == Review.reservation_id)
        .where(Reservation.user_id == user_id)
    ) or 0
    items = list(
        session.scalars(
            select(Review)
            .join(Reservation, Reservation.id == Review.reservation_id)
            .options(*_review_options())
            .where(Reservation.user_id == user_id)
            .order_by(Review.updated_at.desc(), Review.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return PageResponse(
        items=items,
        page=page,
        page_size=page_size,
        total=total,
        total_pages=(total + page_size - 1) // page_size if total else 0,
    )

