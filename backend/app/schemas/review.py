from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.timezone import from_campus_naive
from app.schemas.reservation import ReservationVenueSummary
from app.schemas.venue import PageResponse


class ReviewCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rating: int = Field(ge=1, le=5)
    content: str | None = Field(default=None, max_length=500)

    @field_validator("content", mode="before")
    @classmethod
    def normalize_content(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip() or None
        return value


class ReviewUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rating: int | None = Field(default=None, ge=1, le=5)
    content: str | None = Field(default=None, max_length=500)

    @field_validator("content", mode="before")
    @classmethod
    def normalize_content(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip() or None
        return value

    @model_validator(mode="after")
    def require_update(self) -> "ReviewUpdate":
        if not self.model_fields_set:
            raise ValueError("至少需要修改评分或内容")
        if "rating" in self.model_fields_set and self.rating is None:
            raise ValueError("评分不能为空")
        return self


class PublicReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    rating: int
    content: str | None
    created_at: datetime
    updated_at: datetime

    @field_validator("created_at", "updated_at", mode="before")
    @classmethod
    def attach_timezone(cls, value: datetime) -> datetime:
        return from_campus_naive(value)


class VenueReviewsResponse(BaseModel):
    venue_id: int
    average_rating: float | None
    review_count: int
    items: PageResponse[PublicReviewResponse]


class MyReviewReservation(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    start_at: datetime
    end_at: datetime
    venue: ReservationVenueSummary

    @field_validator("start_at", "end_at", mode="before")
    @classmethod
    def attach_timezone(cls, value: datetime) -> datetime:
        return from_campus_naive(value)


class MyReviewResponse(PublicReviewResponse):
    reservation: MyReviewReservation

