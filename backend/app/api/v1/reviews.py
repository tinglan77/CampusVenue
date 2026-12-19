from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.session import get_db
from app.models import User
from app.schemas.review import (
    MyReviewResponse,
    PublicReviewResponse,
    ReviewCreate,
    ReviewUpdate,
    VenueReviewsResponse,
)
from app.schemas.venue import PageResponse
from app.services import review_service

router = APIRouter(tags=["评价"])


@router.post(
    "/reservations/{reservation_id}/review",
    response_model=MyReviewResponse,
    status_code=status.HTTP_201_CREATED,
    summary="评价本人已完成的预约",
)
def create_reservation_review(
    reservation_id: int,
    payload: ReviewCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db)],
) -> MyReviewResponse:
    return MyReviewResponse.model_validate(
        review_service.create_review(
            session,
            current_user.id,
            reservation_id,
            payload,
        )
    )


@router.patch(
    "/reviews/{review_id}",
    response_model=MyReviewResponse,
    summary="修改本人的评价",
)
def update_my_review(
    review_id: int,
    payload: ReviewUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db)],
) -> MyReviewResponse:
    return MyReviewResponse.model_validate(
        review_service.update_review(
            session,
            current_user.id,
            review_id,
            payload,
        )
    )


@router.get(
    "/venues/{venue_id}/reviews",
    response_model=VenueReviewsResponse,
    summary="查看公开场地评价和平均分",
)
def read_venue_reviews(
    venue_id: int,
    session: Annotated[Session, Depends(get_db)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 10,
) -> VenueReviewsResponse:
    venue_id, average, count, result = review_service.get_venue_reviews(
        session,
        venue_id,
        page=page,
        page_size=page_size,
    )
    return VenueReviewsResponse(
        venue_id=venue_id,
        average_rating=average,
        review_count=count,
        items=PageResponse[PublicReviewResponse](
            items=[
                PublicReviewResponse.model_validate(item)
                for item in result.items
            ],
            page=result.page,
            page_size=result.page_size,
            total=result.total,
            total_pages=result.total_pages,
        ),
    )


@router.get(
    "/my-reviews",
    response_model=PageResponse[MyReviewResponse],
    summary="分页查看本人评价",
)
def read_my_reviews(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 10,
) -> PageResponse[MyReviewResponse]:
    result = review_service.list_my_reviews(
        session,
        current_user.id,
        page=page,
        page_size=page_size,
    )
    return PageResponse[MyReviewResponse](
        items=[MyReviewResponse.model_validate(item) for item in result.items],
        page=result.page,
        page_size=result.page_size,
        total=result.total,
        total_pages=result.total_pages,
    )

