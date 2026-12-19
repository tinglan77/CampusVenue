from datetime import date

from sqlalchemy import case, func, select

from app.core.timezone import campus_now
from app.models import (
    Reservation,
    Review,
    Role,
    User,
    Venue,
    VenueCategory,
)
from app.models.venue_category import CategoryStatus
from app.models.venue import VenueStatus
from app.schemas.statistics import (
    AdminOverviewResponse,
    CategoryUsageItem,
    PersonalStatisticsResponse,
    PopularVenueItem,
    ReservationOverview,
    ReservationStatisticsResponse,
    ReservationTrendPoint,
    UserOverview,
    VenueOverview,
    VenueStatisticsResponse,
)

EFFECTIVE_USAGE_STATUSES = ("APPROVED", "COMPLETED")
USAGE_DEFINITION = "有效使用次数仅统计当前状态为 APPROVED 或 COMPLETED 的预约"


def get_overview(session) -> AdminOverviewResponse:
    user_total = session.scalar(select(func.count()).select_from(User)) or 0
    user_active = session.scalar(
        select(func.count()).select_from(User).where(User.status == "ACTIVE")
    ) or 0
    venue_total = session.scalar(select(func.count()).select_from(Venue)) or 0
    venue_open = session.scalar(
        select(func.count())
        .select_from(Venue)
        .where(Venue.status == VenueStatus.OPEN.value)
    ) or 0
    counts = {
        status: count
        for status, count in session.execute(
            select(Reservation.status, func.count()).group_by(Reservation.status)
        )
    }
    return AdminOverviewResponse(
        users=UserOverview(total=user_total, active=user_active),
        venues=VenueOverview(total=venue_total, open=venue_open),
        reservations=ReservationOverview(
            total=sum(counts.values()),
            pending=counts.get("PENDING", 0),
            approved=counts.get("APPROVED", 0),
            rejected=counts.get("REJECTED", 0),
            cancelled=counts.get("CANCELLED", 0),
            completed=counts.get("COMPLETED", 0),
        ),
    )


def _recent_months(count: int) -> list[str]:
    current = campus_now().date()
    year, month = current.year, current.month
    result = []
    for _ in range(count):
        result.append(f"{year:04d}-{month:02d}")
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    return list(reversed(result))


def get_reservation_statistics(session, months: int = 12) -> ReservationStatisticsResponse:
    month_keys = _recent_months(months)
    earliest = date(int(month_keys[0][:4]), int(month_keys[0][5:]), 1)

    submissions = {
        month: count
        for month, count in session.execute(
            select(
                func.date_format(Reservation.created_at, "%Y-%m"),
                func.count(),
            )
            .where(Reservation.created_at >= earliest)
            .group_by(func.date_format(Reservation.created_at, "%Y-%m"))
        )
    }
    approved = {
        month: count
        for month, count in session.execute(
            select(
                func.date_format(Reservation.reviewed_at, "%Y-%m"),
                func.count(),
            )
            .where(
                Reservation.reviewed_at.is_not(None),
                Reservation.status.in_(("APPROVED", "COMPLETED")),
            )
            .group_by(func.date_format(Reservation.reviewed_at, "%Y-%m"))
        )
    }
    rejected = {
        month: count
        for month, count in session.execute(
            select(
                func.date_format(Reservation.reviewed_at, "%Y-%m"),
                func.count(),
            )
            .where(
                Reservation.reviewed_at.is_not(None),
                Reservation.status == "REJECTED",
            )
            .group_by(func.date_format(Reservation.reviewed_at, "%Y-%m"))
        )
    }
    return ReservationStatisticsResponse(
        months=months,
        trend=[
            ReservationTrendPoint(
                month=month,
                submitted=submissions.get(month, 0),
                approved=approved.get(month, 0),
                rejected=rejected.get(month, 0),
            )
            for month in month_keys
        ],
    )


def get_venue_statistics(session) -> VenueStatisticsResponse:
    effective = Reservation.status.in_(EFFECTIVE_USAGE_STATUSES)
    popular_rows = session.execute(
        select(
            Venue.id,
            Venue.name,
            VenueCategory.name,
            func.count(Reservation.id),
            func.sum(case((Reservation.status == "COMPLETED", 1), else_=0)),
        )
        .join(VenueCategory, VenueCategory.id == Venue.category_id)
        .join(Reservation, Reservation.venue_id == Venue.id)
        .where(effective)
        .group_by(Venue.id, Venue.name, VenueCategory.name)
        .order_by(func.count(Reservation.id).desc(), Venue.name.asc())
        .limit(5)
    )
    categories = session.execute(
        select(
            VenueCategory.id,
            VenueCategory.name,
            func.count(func.distinct(Venue.id)),
            func.count(Reservation.id),
        )
        .outerjoin(Venue, Venue.category_id == VenueCategory.id)
        .outerjoin(
            Reservation,
            (Reservation.venue_id == Venue.id) & effective,
        )
        .group_by(VenueCategory.id, VenueCategory.name)
        .order_by(VenueCategory.sort_order.asc(), VenueCategory.name.asc())
    )
    return VenueStatisticsResponse(
        usage_definition=USAGE_DEFINITION,
        popular_venues=[
            PopularVenueItem(
                venue_id=venue_id,
                venue_name=venue_name,
                category_name=category_name,
                reservation_count=int(reservation_count or 0),
                completed_count=int(completed_count or 0),
            )
            for venue_id, venue_name, category_name, reservation_count, completed_count in popular_rows
        ],
        categories=[
            CategoryUsageItem(
                category_id=category_id,
                category_name=category_name,
                venue_count=int(venue_count or 0),
                reservation_count=int(reservation_count or 0),
            )
            for category_id, category_name, venue_count, reservation_count in categories
        ],
    )


def get_personal_statistics(
    session,
    user_id: int,
) -> PersonalStatisticsResponse:
    counts = {
        status: count
        for status, count in session.execute(
            select(Reservation.status, func.count())
            .where(Reservation.user_id == user_id)
            .group_by(Reservation.status)
        )
    }
    reviewed = session.scalar(
        select(func.count())
        .select_from(Review)
        .join(Reservation, Reservation.id == Review.reservation_id)
        .where(Reservation.user_id == user_id)
    ) or 0
    return PersonalStatisticsResponse(
        total=sum(counts.values()),
        pending=counts.get("PENDING", 0),
        approved=counts.get("APPROVED", 0),
        rejected=counts.get("REJECTED", 0),
        cancelled=counts.get("CANCELLED", 0),
        completed=counts.get("COMPLETED", 0),
        reviewed=reviewed,
    )

