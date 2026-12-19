from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.dependencies import require_admin
from app.models import User
from app.schemas.admin import AdminDashboardResponse
from app.schemas.user import UserResponse

router = APIRouter(prefix="/admin", tags=["管理员"])


@router.get(
    "/dashboard",
    response_model=AdminDashboardResponse,
    summary="验证管理员访问权限",
)
def read_admin_dashboard(
    current_admin: Annotated[User, Depends(require_admin)],
) -> AdminDashboardResponse:
    return AdminDashboardResponse(
        message="管理员权限验证通过",
        user=UserResponse.model_validate(current_admin),
    )

