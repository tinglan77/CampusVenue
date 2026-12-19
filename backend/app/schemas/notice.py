from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.timezone import from_campus_naive
from app.models.notice import NoticeStatus


def _trim_required(value: Any) -> Any:
    return value.strip() if isinstance(value, str) else value


class NoticeCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=20000)

    @field_validator("title", "content", mode="before")
    @classmethod
    def trim_fields(cls, value: Any) -> Any:
        return _trim_required(value)


class NoticeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=200)
    content: str | None = Field(default=None, min_length=1, max_length=20000)

    @field_validator("title", "content", mode="before")
    @classmethod
    def trim_fields(cls, value: Any) -> Any:
        return _trim_required(value)

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> "NoticeUpdate":
        if not self.model_fields_set:
            raise ValueError("至少需要修改一个字段")
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("标题和正文不能设置为空")
        return self


class NoticeCreator(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    real_name: str | None


class NoticePublicResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    content: str
    published_at: datetime
    updated_at: datetime

    @field_validator("published_at", "updated_at", mode="before")
    @classmethod
    def attach_timezone(cls, value: datetime | None) -> datetime | None:
        return from_campus_naive(value) if value is not None else None


class NoticeAdminResponse(NoticePublicResponse):
    status: NoticeStatus
    creator: NoticeCreator
    created_at: datetime
    published_at: datetime | None

    @field_validator("published_at", "created_at", mode="before")
    @classmethod
    def attach_optional_timezone(cls, value: datetime | None) -> datetime | None:
        return from_campus_naive(value) if value is not None else None

