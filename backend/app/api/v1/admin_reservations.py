from datetime import date
from typing import Annotated

from fastapi import APIRouter, Body, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import require_admin
from app.db.session import get_db
from app.models import User
from app.schemas.reservation import (
    AdminReservationResponse,
    ReservationReject,
    ReservationReview,
)
from app.schemas.venue import PageResponse
from app.services import reservation_review_service

router = APIRouter(prefix="/admin/reservations", tags=["预约审核"])


@router.get(
    "",
    response_model=PageResponse[AdminReservationResponse],
    summary="管理员分页查询预约",
)
def read_admin_reservations(
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 10,
    reservation_status: Annotated[str, Query(alias="status")] = "PENDING",
    keyword: Annotated[str | None, Query(max_length=100)] = None,
    venue_id: Annotated[int | None, Query(gt=0)] = None,
    category_id: Annotated[int | None, Query(gt=0)] = None,
    date_from: date | None = None,
    date_to: date | None = None,
    sort_by: str = "pending_first",
) -> PageResponse[AdminReservationResponse]:
    del current_admin
    result = reservation_review_service.list_admin_reservations(
        session,
        page=page,
        page_size=page_size,
        status_filter=reservation_status,
        keyword=keyword,
        venue_id=venue_id,
        category_id=category_id,
        date_from=date_from,
        date_to=date_to,
        sort_by=sort_by,
    )
    return PageResponse[AdminReservationResponse](
        items=[
            AdminReservationResponse.model_validate(item)
            for item in result.items
        ],
        page=result.page,
        page_size=result.page_size,
        total=result.total,
        total_pages=result.total_pages,
    )


@router.get(
    "/{reservation_id}",
    response_model=AdminReservationResponse,
    summary="管理员查看预约审核详情",
)
def read_admin_reservation(
    reservation_id: int,
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
) -> AdminReservationResponse:
    del current_admin
    return AdminReservationResponse.model_validate(
        reservation_review_service.get_admin_reservation(session, reservation_id)
    )


@router.post(
    "/{reservation_id}/approve",
    response_model=AdminReservationResponse,
    summary="批准待审核预约",
)
def approve_admin_reservation(
    reservation_id: int,
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
    payload: Annotated[ReservationReview | None, Body()] = None,
) -> AdminReservationResponse:
    return AdminReservationResponse.model_validate(
        reservation_review_service.approve_reservation(
            session,
            current_admin,
            reservation_id,
            payload or ReservationReview(),
        )
    )


@router.post(
    "/{reservation_id}/reject",
    response_model=AdminReservationResponse,
    summary="拒绝待审核预约",
)
def reject_admin_reservation(
    reservation_id: int,
    payload: ReservationReject,
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
) -> AdminReservationResponse:
    return AdminReservationResponse.model_validate(
        reservation_review_service.reject_reservation(
            session,
            current_admin,
            reservation_id,
            payload,
        )
    )


@router.post(
    "/{reservation_id}/complete",
    response_model=AdminReservationResponse,
    summary="将已结束的已批准预约标记为完成",
)
def complete_admin_reservation(
    reservation_id: int,
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
) -> AdminReservationResponse:
    del current_admin
    return AdminReservationResponse.model_validate(
        reservation_review_service.complete_reservation(
            session,
            reservation_id,
        )
    )

