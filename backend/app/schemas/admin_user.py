from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator

from app.core.timezone import from_campus_naive
from app.models.user import UserStatus
from app.schemas.user import RoleSummary


class AdminUserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    real_name: str | None
    student_no: str | None
    role: RoleSummary
    status: UserStatus
    created_at: datetime

    @field_validator("created_at", mode="before")
    @classmethod
    def attach_timezone(cls, value: datetime) -> datetime:
        return from_campus_naive(value)


class UserReservationOverview(BaseModel):
    total: int
    pending: int
    approved: int
    rejected: int
    cancelled: int
    completed: int


class AdminUserDetail(AdminUserResponse):
    email: str | None
    phone: str | None
    reservation_stats: UserReservationOverview


class UserStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: UserStatus


class UserRoleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role_code: Literal["USER", "ADMIN"]

