from datetime import datetime, time
from typing import Any, Generic, TypeVar

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.models.venue import VenueStatus
from app.models.venue_category import CategoryStatus

T = TypeVar("T")


class PageResponse(BaseModel, Generic[T]):
    items: list[T]
    page: int
    page_size: int
    total: int
    total_pages: int


def _blank_to_none(value: Any) -> Any:
    if isinstance(value, str):
        return value.strip() or None
    return value


class VenueCategoryBase(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    description: str | None = Field(default=None, max_length=255)
    sort_order: int = Field(default=0, ge=0)
    status: CategoryStatus = CategoryStatus.ACTIVE

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value

    @field_validator("description", mode="before")
    @classmethod
    def normalize_description(cls, value: Any) -> Any:
        return _blank_to_none(value)


class VenueCategoryCreate(VenueCategoryBase):
    pass


class VenueCategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=50)
    description: str | None = Field(default=None, max_length=255)
    sort_order: int | None = Field(default=None, ge=0)
    status: CategoryStatus | None = None

    @field_validator("name", "description", mode="before")
    @classmethod
    def trim_update_values(cls, value: Any) -> Any:
        return _blank_to_none(value)


class VenueCategoryResponse(VenueCategoryBase):
    model_config = ConfigDict(from_attributes=True)

    id: int


class FacilityBase(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    description: str | None = Field(default=None, max_length=255)

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value

    @field_validator("description", mode="before")
    @classmethod
    def normalize_description(cls, value: Any) -> Any:
        return _blank_to_none(value)


class FacilityCreate(FacilityBase):
    pass


class FacilityUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=50)
    description: str | None = Field(default=None, max_length=255)

    @field_validator("name", "description", mode="before")
    @classmethod
    def trim_update_values(cls, value: Any) -> Any:
        return _blank_to_none(value)


class FacilityResponse(FacilityBase):
    model_config = ConfigDict(from_attributes=True)

    id: int


class VenueFacilitySummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    status: VenueStatus


class FacilityAdminResponse(FacilityResponse):
    venue_count: int = 0
    used_by_venues: list[VenueFacilitySummary] = Field(default_factory=list)


def _validate_facility_ids(value: list[int] | None) -> list[int] | None:
    if value is None:
        return None
    if any(facility_id <= 0 for facility_id in value):
        raise ValueError("设施 ID 必须是正整数")
    if len(value) != len(set(value)):
        raise ValueError("设施 ID 不能重复")
    return value


class VenueBase(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    location: str = Field(min_length=1, max_length=100)
    capacity: int = Field(gt=0, le=1_000_000)
    description: str | None = Field(default=None, max_length=2000)
    image_url: str | None = Field(default=None, max_length=255)
    status: VenueStatus = VenueStatus.OPEN
    open_time: time
    close_time: time
    facility_ids: list[int] = Field(default_factory=list)

    @field_validator("name", "location", mode="before")
    @classmethod
    def trim_required_strings(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value

    @field_validator("description", "image_url", mode="before")
    @classmethod
    def normalize_optional_strings(cls, value: Any) -> Any:
        return _blank_to_none(value)

    @field_validator("facility_ids")
    @classmethod
    def validate_facility_ids(cls, value: list[int]) -> list[int]:
        return _validate_facility_ids(value) or []

    @model_validator(mode="after")
    def validate_opening_hours(self) -> "VenueBase":
        if self.open_time >= self.close_time:
            raise ValueError("开放结束时间必须晚于开始时间")
        return self


class VenueCreate(VenueBase):
    category_id: int = Field(gt=0)


class VenueUpdate(BaseModel):
    category_id: int | None = Field(default=None, gt=0)
    name: str | None = Field(default=None, min_length=1, max_length=100)
    location: str | None = Field(default=None, min_length=1, max_length=100)
    capacity: int | None = Field(default=None, gt=0, le=1_000_000)
    description: str | None = Field(default=None, max_length=2000)
    image_url: str | None = Field(default=None, max_length=255)
    status: VenueStatus | None = None
    open_time: time | None = None
    close_time: time | None = None
    facility_ids: list[int] | None = None

    @field_validator("name", "location", mode="before")
    @classmethod
    def trim_required_strings(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value

    @field_validator("description", "image_url", mode="before")
    @classmethod
    def normalize_optional_strings(cls, value: Any) -> Any:
        return _blank_to_none(value)

    @field_validator("facility_ids")
    @classmethod
    def validate_facility_ids(cls, value: list[int] | None) -> list[int] | None:
        return _validate_facility_ids(value)

    @model_validator(mode="after")
    def validate_provided_hours(self) -> "VenueUpdate":
        if (
            self.open_time is not None
            and self.close_time is not None
            and self.open_time >= self.close_time
        ):
            raise ValueError("开放结束时间必须晚于开始时间")
        return self


class VenueFacilitiesUpdate(BaseModel):
    facility_ids: list[int] = Field(default_factory=list)

    @field_validator("facility_ids")
    @classmethod
    def validate_ids(cls, value: list[int]) -> list[int]:
        return _validate_facility_ids(value) or []


class VenuePublicResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    location: str
    capacity: int
    description: str | None
    image_url: str | None
    status: VenueStatus
    open_time: time
    close_time: time
    category: VenueCategoryResponse
    facilities: list[FacilityResponse]
    average_rating: float | None = None
    review_count: int = 0


class VenueAdminResponse(VenuePublicResponse):
    category_id: int
    created_at: datetime
    updated_at: datetime

