from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.venue import (
    FacilityResponse,
    PageResponse,
    VenueCategoryResponse,
    VenuePublicResponse,
)
from app.services import category_service, facility_service, review_service, venue_service

router = APIRouter(tags=["场地资源"])


@router.get(
    "/categories",
    response_model=list[VenueCategoryResponse],
    summary="查看启用的场地分类",
)
def read_public_categories(
    session: Annotated[Session, Depends(get_db)],
) -> list[VenueCategoryResponse]:
    return [
        VenueCategoryResponse.model_validate(item)
        for item in category_service.list_public_categories(session)
    ]


@router.get(
    "/facilities",
    response_model=list[FacilityResponse],
    summary="查看公开场地使用的设施",
)
def read_public_facilities(
    session: Annotated[Session, Depends(get_db)],
) -> list[FacilityResponse]:
    return [
        FacilityResponse.model_validate(item)
        for item in facility_service.list_public_facilities(session)
    ]


@router.get(
    "/venues",
    response_model=PageResponse[VenuePublicResponse],
    summary="分页查询公开场地",
)
def read_public_venues(
    session: Annotated[Session, Depends(get_db)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 12,
    keyword: Annotated[str | None, Query(max_length=100)] = None,
    category_id: Annotated[int | None, Query(gt=0)] = None,
    facility_id: Annotated[int | None, Query(gt=0)] = None,
    sort_by: str = "created_at_desc",
) -> PageResponse[VenuePublicResponse]:
    result = venue_service.list_venues(
        session,
        page=page,
        page_size=page_size,
        keyword=keyword,
        category_id=category_id,
        facility_id=facility_id,
        sort_by=sort_by,
        public_only=True,
    )
    summaries = review_service.venue_rating_summaries(
        session,
        [item.id for item in result.items],
    )
    public_items = []
    for item in result.items:
        average_rating, review_count = summaries.get(item.id, (None, 0))
        public_items.append(
            VenuePublicResponse.model_validate(item).model_copy(
                update={
                    "average_rating": average_rating,
                    "review_count": review_count,
                }
            )
        )
    return PageResponse[VenuePublicResponse](
        items=public_items,
        page=result.page,
        page_size=result.page_size,
        total=result.total,
        total_pages=result.total_pages,
    )


@router.get(
    "/venues/{venue_id}",
    response_model=VenuePublicResponse,
    summary="查看公开场地详情",
)
def read_public_venue(
    venue_id: int,
    session: Annotated[Session, Depends(get_db)],
) -> VenuePublicResponse:
    venue = venue_service.get_public_venue(session, venue_id)
    average_rating, review_count = review_service.venue_rating_summaries(
        session,
        [venue.id],
    ).get(venue.id, (None, 0))
    return VenuePublicResponse.model_validate(venue).model_copy(
        update={
            "average_rating": average_rating,
            "review_count": review_count,
        }
    )

