from datetime import date
from typing import Annotated

from fastapi import APIRouter, Body, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.session import get_db
from app.models import ReservationStatus, User
from app.schemas.reservation import (
    ReservationCancel,
    ReservationCreate,
    ReservationResponse,
    VenueAvailabilityResponse,
)
from app.schemas.venue import PageResponse
from app.services import reservation_service

router = APIRouter(tags=["预约"])


@router.get(
    "/venues/{venue_id}/availability",
    response_model=VenueAvailabilityResponse,
    summary="查询场地指定日期的占用与可用时段",
)
def read_venue_availability(
    venue_id: int,
    day: Annotated[date, Query(alias="date")],
    session: Annotated[Session, Depends(get_db)],
) -> VenueAvailabilityResponse:
    return VenueAvailabilityResponse.model_validate(
        reservation_service.get_venue_availability(session, venue_id, day)
    )


@router.post(
    "/venues/{venue_id}/reservations",
    response_model=ReservationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="提交场地预约",
)
def create_reservation(
    venue_id: int,
    payload: ReservationCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db)],
) -> ReservationResponse:
    return ReservationResponse.model_validate(
        reservation_service.create_reservation(
            session,
            current_user,
            venue_id,
            payload,
        )
    )


@router.get(
    "/reservations",
    response_model=PageResponse[ReservationResponse],
    summary="分页查询我的预约",
)
def read_my_reservations(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 10,
    reservation_status: Annotated[
        ReservationStatus | None,
        Query(alias="status"),
    ] = None,
    date_from: date | None = None,
    date_to: date | None = None,
    sort_by: str = "created_at_desc",
) -> PageResponse[ReservationResponse]:
    result = reservation_service.list_user_reservations(
        session,
        current_user.id,
        page=page,
        page_size=page_size,
        status=reservation_status,
        date_from=date_from,
        date_to=date_to,
        sort_by=sort_by,
    )
    return PageResponse[ReservationResponse](
        items=[
            ReservationResponse.model_validate(item) for item in result.items
        ],
        page=result.page,
        page_size=result.page_size,
        total=result.total,
        total_pages=result.total_pages,
    )


@router.get(
    "/reservations/{reservation_id}",
    response_model=ReservationResponse,
    summary="查看我的预约详情",
)
def read_my_reservation(
    reservation_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db)],
) -> ReservationResponse:
    return ReservationResponse.model_validate(
        reservation_service.get_user_reservation(
            session,
            current_user.id,
            reservation_id,
        )
    )


@router.post(
    "/reservations/{reservation_id}/cancel",
    response_model=ReservationResponse,
    summary="取消我的预约",
)
def cancel_my_reservation(
    reservation_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db)],
    payload: Annotated[ReservationCancel | None, Body()] = None,
) -> ReservationResponse:
    return ReservationResponse.model_validate(
        reservation_service.cancel_reservation(
            session,
            current_user.id,
            reservation_id,
            payload or ReservationCancel(),
        )
    )

