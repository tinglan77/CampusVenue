from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_admin
from app.db.session import get_db
from app.models import NoticeStatus, User
from app.schemas.notice import (
    NoticeAdminResponse,
    NoticeCreate,
    NoticePublicResponse,
    NoticeUpdate,
)
from app.schemas.venue import PageResponse
from app.services import notice_service

router = APIRouter(tags=["公告"])
admin_router = APIRouter(prefix="/admin/notices", tags=["公告管理"])


@router.get(
    "/notices",
    response_model=PageResponse[NoticePublicResponse],
    summary="分页查询已发布公告",
)
def read_public_notices(
    session: Annotated[Session, Depends(get_db)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 10,
    keyword: Annotated[str | None, Query(max_length=100)] = None,
) -> PageResponse[NoticePublicResponse]:
    result = notice_service.list_public_notices(
        session,
        page=page,
        page_size=page_size,
        keyword=keyword,
    )
    return PageResponse[NoticePublicResponse](
        items=[NoticePublicResponse.model_validate(item) for item in result.items],
        page=result.page,
        page_size=result.page_size,
        total=result.total,
        total_pages=result.total_pages,
    )


@router.get(
    "/notices/{notice_id}",
    response_model=NoticePublicResponse,
    summary="查看已发布公告详情",
)
def read_public_notice(
    notice_id: int,
    session: Annotated[Session, Depends(get_db)],
) -> NoticePublicResponse:
    return NoticePublicResponse.model_validate(
        notice_service.get_public_notice(session, notice_id)
    )


@admin_router.get("", response_model=PageResponse[NoticeAdminResponse])
def read_admin_notices(
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 15,
    keyword: Annotated[str | None, Query(max_length=100)] = None,
    notice_status: Annotated[NoticeStatus | None, Query(alias="status")] = None,
    sort_by: str = "updated_at_desc",
) -> PageResponse[NoticeAdminResponse]:
    del current_admin
    result = notice_service.list_admin_notices(
        session,
        page=page,
        page_size=page_size,
        keyword=keyword,
        status=notice_status,
        sort_by=sort_by,
    )
    return PageResponse[NoticeAdminResponse](
        items=[NoticeAdminResponse.model_validate(item) for item in result.items],
        page=result.page,
        page_size=result.page_size,
        total=result.total,
        total_pages=result.total_pages,
    )


@admin_router.post(
    "",
    response_model=NoticeAdminResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_admin_notice(
    payload: NoticeCreate,
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
) -> NoticeAdminResponse:
    return NoticeAdminResponse.model_validate(
        notice_service.create_notice(session, current_admin, payload)
    )


@admin_router.get("/{notice_id}", response_model=NoticeAdminResponse)
def read_admin_notice(
    notice_id: int,
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
) -> NoticeAdminResponse:
    del current_admin
    return NoticeAdminResponse.model_validate(
        notice_service.get_admin_notice(session, notice_id)
    )


@admin_router.patch("/{notice_id}", response_model=NoticeAdminResponse)
def update_admin_notice(
    notice_id: int,
    payload: NoticeUpdate,
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
) -> NoticeAdminResponse:
    del current_admin
    return NoticeAdminResponse.model_validate(
        notice_service.update_notice(session, notice_id, payload)
    )


@admin_router.post("/{notice_id}/publish", response_model=NoticeAdminResponse)
def publish_admin_notice(
    notice_id: int,
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
) -> NoticeAdminResponse:
    del current_admin
    return NoticeAdminResponse.model_validate(
        notice_service.transition_notice(session, notice_id, "publish")
    )


@admin_router.post("/{notice_id}/unpublish", response_model=NoticeAdminResponse)
def unpublish_admin_notice(
    notice_id: int,
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
) -> NoticeAdminResponse:
    del current_admin
    return NoticeAdminResponse.model_validate(
        notice_service.transition_notice(session, notice_id, "unpublish")
    )


@admin_router.post("/{notice_id}/archive", response_model=NoticeAdminResponse)
def archive_admin_notice(
    notice_id: int,
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
) -> NoticeAdminResponse:
    del current_admin
    return NoticeAdminResponse.model_validate(
        notice_service.transition_notice(session, notice_id, "archive")
    )


@admin_router.delete(
    "/{notice_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def delete_admin_notice(
    notice_id: int,
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
) -> Response:
    del current_admin
    notice_service.delete_draft_notice(session, notice_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

