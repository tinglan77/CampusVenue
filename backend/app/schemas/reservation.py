from datetime import date, datetime, time
from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.core.timezone import from_campus_naive, require_campus_aware
from app.models.reservation import ReservationStatus
from app.schemas.venue import FacilityResponse, VenueCategoryResponse


class ReservationVenueSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    location: str
    category: VenueCategoryResponse


class ReservationCreate(BaseModel):
    """Only user-managed fields; ownership and status are server-controlled."""

    model_config = ConfigDict(extra="forbid")

    start_at: datetime
    end_at: datetime
    people_count: int = Field(gt=0, le=1_000_000)
    purpose: str = Field(min_length=1, max_length=500)

    @field_validator("start_at", "end_at")
    @classmethod
    def normalize_datetime(cls, value: datetime) -> datetime:
        return require_campus_aware(value)

    @field_validator("purpose", mode="before")
    @classmethod
    def trim_purpose(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def validate_time_range(self) -> "ReservationCreate":
        if self.start_at >= self.end_at:
            raise ValueError("预约结束时间必须晚于开始时间")
        if self.start_at.date() != self.end_at.date():
            raise ValueError("预约必须在同一自然日内完成")
        return self


class ReservationCancel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cancel_reason: str | None = Field(default=None, max_length=500)

    @field_validator("cancel_reason", mode="before")
    @classmethod
    def normalize_reason(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip() or None
        return value


class ReservationReview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    review_comment: str | None = Field(default=None, max_length=500)

    @field_validator("review_comment", mode="before")
    @classmethod
    def normalize_comment(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip() or None
        return value


class ReservationReject(BaseModel):
    model_config = ConfigDict(extra="forbid")

    review_comment: str = Field(min_length=1, max_length=500)

    @field_validator("review_comment", mode="before")
    @classmethod
    def trim_reason(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value


class ReservationReviewSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    rating: int
    content: str | None
    updated_at: datetime

    @field_validator("updated_at", mode="before")
    @classmethod
    def attach_timezone(cls, value: datetime) -> datetime:
        return from_campus_naive(value)


class ReservationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    venue_id: int
    venue: ReservationVenueSummary
    start_at: datetime
    end_at: datetime
    people_count: int
    purpose: str
    status: ReservationStatus
    cancel_reason: str | None
    reviewed_at: datetime | None
    review_comment: str | None
    review: ReservationReviewSummary | None
    created_at: datetime

    @field_validator("start_at", "end_at", "created_at", mode="before")
    @classmethod
    def attach_campus_timezone(cls, value: datetime) -> datetime:
        if value is None:
            return value
        return from_campus_naive(value)


class ReservationApplicant(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    real_name: str | None
    student_no: str | None
    status: str


class ReservationReviewer(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    real_name: str | None


class AdminReservationVenue(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    location: str
    capacity: int
    status: str
    open_time: time
    close_time: time
    category: VenueCategoryResponse
    facilities: list[FacilityResponse]


class AdminReservationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    applicant: ReservationApplicant = Field(validation_alias="user")
    venue: AdminReservationVenue
    start_at: datetime
    end_at: datetime
    people_count: int
    purpose: str
    status: ReservationStatus
    cancel_reason: str | None
    reviewer: ReservationReviewer | None
    reviewed_at: datetime | None
    review_comment: str | None
    created_at: datetime

    @field_validator("start_at", "end_at", "reviewed_at", "created_at", mode="before")
    @classmethod
    def attach_campus_timezone(cls, value: datetime) -> datetime:
        if value is None:
            return value
        return from_campus_naive(value)


class AvailabilityInterval(BaseModel):
    start_at: datetime
    end_at: datetime

    @field_validator("start_at", "end_at", mode="before")
    @classmethod
    def attach_campus_timezone(cls, value: datetime) -> datetime:
        return from_campus_naive(value)


class VenueAvailabilityResponse(BaseModel):
    venue_id: int
    date: date
    open_time: time
    close_time: time
    occupied: list[AvailabilityInterval]
    available: list[AvailabilityInterval]

