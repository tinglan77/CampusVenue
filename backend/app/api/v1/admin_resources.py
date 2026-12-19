from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_admin
from app.db.session import get_db
from app.models import User, VenueStatus
from app.models.venue_category import CategoryStatus
from app.schemas.venue import (
    FacilityAdminResponse,
    FacilityCreate,
    FacilityResponse,
    FacilityUpdate,
    PageResponse,
    VenueAdminResponse,
    VenueCategoryCreate,
    VenueCategoryResponse,
    VenueCategoryUpdate,
    VenueCreate,
    VenueFacilitiesUpdate,
    VenueFacilitySummary,
    VenueUpdate,
)
from app.services import category_service, facility_service, venue_service
from app.services.resource_errors import PageResult

router = APIRouter(prefix="/admin", tags=["场地资源管理"])


def _category_page(
    result: PageResult,
) -> PageResponse[VenueCategoryResponse]:
    return PageResponse[VenueCategoryResponse](
        items=[
            VenueCategoryResponse.model_validate(item) for item in result.items
        ],
        page=result.page,
        page_size=result.page_size,
        total=result.total,
        total_pages=result.total_pages,
    )


def _facility_page(
    session: Session,
    result: PageResult,
) -> PageResponse[FacilityAdminResponse]:
    counts = facility_service.usage_counts(
        session,
        [item.id for item in result.items],
    )
    items = [
        FacilityAdminResponse.model_validate(item).model_copy(
            update={"venue_count": counts.get(item.id, 0)}
        )
        for item in result.items
    ]
    return PageResponse[FacilityAdminResponse](
        items=items,
        page=result.page,
        page_size=result.page_size,
        total=result.total,
        total_pages=result.total_pages,
    )


def _venue_page(result: PageResult) -> PageResponse[VenueAdminResponse]:
    return PageResponse[VenueAdminResponse](
        items=[VenueAdminResponse.model_validate(item) for item in result.items],
        page=result.page,
        page_size=result.page_size,
        total=result.total,
        total_pages=result.total_pages,
    )


@router.get(
    "/categories",
    response_model=PageResponse[VenueCategoryResponse],
    summary="分页查询全部场地分类",
)
def read_admin_categories(
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    keyword: Annotated[str | None, Query(max_length=100)] = None,
    category_status: Annotated[CategoryStatus | None, Query(alias="status")] = None,
) -> PageResponse[VenueCategoryResponse]:
    del current_admin
    return _category_page(
        category_service.list_admin_categories(
            session,
            page=page,
            page_size=page_size,
            keyword=keyword,
            status=category_status,
        )
    )


@router.post(
    "/categories",
    response_model=VenueCategoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="创建场地分类",
)
def create_admin_category(
    payload: VenueCategoryCreate,
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
) -> VenueCategoryResponse:
    del current_admin
    return VenueCategoryResponse.model_validate(
        category_service.create_category(session, payload)
    )


@router.get(
    "/categories/{category_id}",
    response_model=VenueCategoryResponse,
    summary="查看场地分类详情",
)
def read_admin_category(
    category_id: int,
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
) -> VenueCategoryResponse:
    del current_admin
    return VenueCategoryResponse.model_validate(
        category_service.get_category(session, category_id)
    )


@router.patch(
    "/categories/{category_id}",
    response_model=VenueCategoryResponse,
    summary="修改场地分类",
)
def update_admin_category(
    category_id: int,
    payload: VenueCategoryUpdate,
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
) -> VenueCategoryResponse:
    del current_admin
    return VenueCategoryResponse.model_validate(
        category_service.update_category(session, category_id, payload)
    )


@router.delete(
    "/categories/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="删除未被使用的场地分类",
)
def delete_admin_category(
    category_id: int,
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
) -> Response:
    del current_admin
    category_service.delete_category(session, category_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/facilities",
    response_model=PageResponse[FacilityAdminResponse],
    summary="分页查询全部设施及使用数量",
)
def read_admin_facilities(
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    keyword: Annotated[str | None, Query(max_length=100)] = None,
) -> PageResponse[FacilityAdminResponse]:
    del current_admin
    return _facility_page(
        session,
        facility_service.list_admin_facilities(
            session,
            page=page,
            page_size=page_size,
            keyword=keyword,
        ),
    )


@router.post(
    "/facilities",
    response_model=FacilityAdminResponse,
    status_code=status.HTTP_201_CREATED,
    summary="创建设施",
)
def create_admin_facility(
    payload: FacilityCreate,
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
) -> FacilityAdminResponse:
    del current_admin
    return FacilityAdminResponse.model_validate(
        facility_service.create_facility(session, payload)
    )


@router.get(
    "/facilities/{facility_id}",
    response_model=FacilityAdminResponse,
    summary="查看设施及使用场地",
)
def read_admin_facility(
    facility_id: int,
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
) -> FacilityAdminResponse:
    del current_admin
    facility = facility_service.get_facility(session, facility_id)
    venues = facility_service.venues_using_facility(session, facility.id)
    response = FacilityAdminResponse.model_validate(facility)
    return response.model_copy(
        update={
            "venue_count": len(venues),
            "used_by_venues": [
                VenueFacilitySummary.model_validate(venue) for venue in venues
            ],
        }
    )


@router.patch(
    "/facilities/{facility_id}",
    response_model=FacilityAdminResponse,
    summary="修改设施",
)
def update_admin_facility(
    facility_id: int,
    payload: FacilityUpdate,
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
) -> FacilityAdminResponse:
    del current_admin
    facility = facility_service.update_facility(session, facility_id, payload)
    return FacilityAdminResponse.model_validate(facility).model_copy(
        update={
            "venue_count": len(
                facility_service.venues_using_facility(session, facility.id)
            )
        }
    )


@router.delete(
    "/facilities/{facility_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="删除未被使用的设施",
)
def delete_admin_facility(
    facility_id: int,
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
) -> Response:
    del current_admin
    facility_service.delete_facility(session, facility_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/venues",
    response_model=PageResponse[VenueAdminResponse],
    summary="分页查询全部场地",
)
def read_admin_venues(
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    keyword: Annotated[str | None, Query(max_length=100)] = None,
    category_id: Annotated[int | None, Query(gt=0)] = None,
    facility_id: Annotated[int | None, Query(gt=0)] = None,
    venue_status: Annotated[VenueStatus | None, Query(alias="status")] = None,
    sort_by: str = "created_at_desc",
) -> PageResponse[VenueAdminResponse]:
    del current_admin
    return _venue_page(
        venue_service.list_venues(
            session,
            page=page,
            page_size=page_size,
            keyword=keyword,
            category_id=category_id,
            facility_id=facility_id,
            status=venue_status,
            sort_by=sort_by,
        )
    )


@router.post(
    "/venues",
    response_model=VenueAdminResponse,
    status_code=status.HTTP_201_CREATED,
    summary="创建场地",
)
def create_admin_venue(
    payload: VenueCreate,
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
) -> VenueAdminResponse:
    del current_admin
    return VenueAdminResponse.model_validate(
        venue_service.create_venue(session, payload)
    )


@router.get(
    "/venues/{venue_id}",
    response_model=VenueAdminResponse,
    summary="查看场地管理详情",
)
def read_admin_venue(
    venue_id: int,
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
) -> VenueAdminResponse:
    del current_admin
    return VenueAdminResponse.model_validate(
        venue_service.get_admin_venue(session, venue_id)
    )


@router.patch(
    "/venues/{venue_id}",
    response_model=VenueAdminResponse,
    summary="修改场地",
)
def update_admin_venue(
    venue_id: int,
    payload: VenueUpdate,
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
) -> VenueAdminResponse:
    del current_admin
    return VenueAdminResponse.model_validate(
        venue_service.update_venue(session, venue_id, payload)
    )


@router.put(
    "/venues/{venue_id}/facilities",
    response_model=VenueAdminResponse,
    summary="整体更新场地设施关联",
)
def update_admin_venue_facilities(
    venue_id: int,
    payload: VenueFacilitiesUpdate,
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
) -> VenueAdminResponse:
    del current_admin
    return VenueAdminResponse.model_validate(
        venue_service.set_venue_facilities(session, venue_id, payload.facility_ids)
    )


@router.delete(
    "/venues/{venue_id}",
    response_model=VenueAdminResponse,
    summary="逻辑停用场地并保留历史数据",
)
def disable_admin_venue(
    venue_id: int,
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
) -> VenueAdminResponse:
    del current_admin
    return VenueAdminResponse.model_validate(
        venue_service.disable_venue(session, venue_id)
    )

