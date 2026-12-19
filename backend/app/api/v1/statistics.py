from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_admin
from app.db.session import get_db
from app.models import User
from app.schemas.statistics import (
    AdminOverviewResponse,
    PersonalStatisticsResponse,
    ReservationStatisticsResponse,
    VenueStatisticsResponse,
)
from app.services import statistics_service

router = APIRouter(tags=["统计"])


@router.get(
    "/admin/statistics/overview",
    response_model=AdminOverviewResponse,
)
def read_admin_overview(
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
) -> AdminOverviewResponse:
    del current_admin
    return statistics_service.get_overview(session)


@router.get(
    "/admin/statistics/reservations",
    response_model=ReservationStatisticsResponse,
)
def read_admin_reservation_statistics(
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
    months: Annotated[int, Query(ge=6, le=12)] = 12,
) -> ReservationStatisticsResponse:
    del current_admin
    return statistics_service.get_reservation_statistics(session, months)


@router.get(
    "/admin/statistics/venues",
    response_model=VenueStatisticsResponse,
)
def read_admin_venue_statistics(
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
) -> VenueStatisticsResponse:
    del current_admin
    return statistics_service.get_venue_statistics(session)


@router.get(
    "/statistics/me",
    response_model=PersonalStatisticsResponse,
)
def read_my_statistics(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db)],
) -> PersonalStatisticsResponse:
    return statistics_service.get_personal_statistics(session, current_user.id)

