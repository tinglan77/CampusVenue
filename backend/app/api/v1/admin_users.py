from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import require_admin
from app.db.session import get_db
from app.models import User
from app.schemas.admin_user import (
    AdminUserDetail,
    AdminUserResponse,
    UserRoleUpdate,
    UserStatusUpdate,
)
from app.schemas.venue import PageResponse
from app.services import user_management_service

router = APIRouter(prefix="/admin/users", tags=["用户管理"])


@router.get(
    "",
    response_model=PageResponse[AdminUserResponse],
    summary="管理员分页查询用户",
)
def read_admin_users(
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 15,
    keyword: Annotated[str | None, Query(max_length=100)] = None,
    role_code: str | None = None,
    status: str | None = None,
    sort_by: str = "created_at_desc",
) -> PageResponse[AdminUserResponse]:
    del current_admin
    result = user_management_service.list_admin_users(
        session,
        page=page,
        page_size=page_size,
        keyword=keyword,
        role_code=role_code,
        status=status,
        sort_by=sort_by,
    )
    return PageResponse[AdminUserResponse](
        items=[AdminUserResponse.model_validate(item) for item in result.items],
        page=result.page,
        page_size=result.page_size,
        total=result.total,
        total_pages=result.total_pages,
    )


@router.get(
    "/{user_id}",
    response_model=AdminUserDetail,
    summary="管理员查看用户详情与预约概况",
)
def read_admin_user(
    user_id: int,
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
) -> AdminUserDetail:
    del current_admin
    user, stats = user_management_service.get_admin_user(session, user_id)
    return AdminUserDetail(
        **AdminUserResponse.model_validate(user).model_dump(),
        email=user.email,
        phone=user.phone,
        reservation_stats=stats,
    )


@router.patch(
    "/{user_id}/status",
    response_model=AdminUserResponse,
    summary="启用或停用用户",
)
def update_admin_user_status(
    user_id: int,
    payload: UserStatusUpdate,
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
) -> AdminUserResponse:
    return AdminUserResponse.model_validate(
        user_management_service.update_user_status(
            session,
            current_admin.id,
            user_id,
            payload.status,
        )
    )


@router.patch(
    "/{user_id}/role",
    response_model=AdminUserResponse,
    summary="调整用户角色",
)
def update_admin_user_role(
    user_id: int,
    payload: UserRoleUpdate,
    current_admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_db)],
) -> AdminUserResponse:
    return AdminUserResponse.model_validate(
        user_management_service.update_user_role(
            session,
            current_admin.id,
            user_id,
            payload.role_code,
        )
    )

