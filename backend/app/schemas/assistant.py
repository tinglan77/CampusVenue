from datetime import date as Date
from datetime import datetime
from datetime import time as Time
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.timezone import from_campus_naive


def _trim_optional(value: Any) -> Any:
    if isinstance(value, str):
        return value.strip() or None
    return value


class RequirementPatch(BaseModel):
    """Untrusted model output; only whitelisted semantic fields are accepted."""

    model_config = ConfigDict(extra="forbid")

    date: Date | None = None
    start_time: Time | None = None
    end_time: Time | None = None
    duration_minutes: int | None = Field(default=None, ge=1, le=1440)
    people_count: int | None = Field(default=None, ge=1, le=1_000_000)
    category_name: str | None = Field(default=None, max_length=50)
    required_facilities: list[str] | None = Field(default=None, max_length=20)
    purpose: str | None = Field(default=None, max_length=200)
    clear_category: bool = False
    clear_facilities: bool = False

    @field_validator("category_name", "purpose", mode="before")
    @classmethod
    def trim_text(cls, value: Any) -> Any:
        return _trim_optional(value)

    @field_validator("required_facilities")
    @classmethod
    def normalize_facilities(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        normalized = []
        for item in value:
            text = item.strip()
            if text and text not in normalized:
                normalized.append(text)
        return normalized


class Requirements(BaseModel):
    date: Date | None = None
    start_time: Time | None = None
    end_time: Time | None = None
    duration_minutes: int | None = None
    people_count: int | None = None
    category_name: str | None = None
    required_facilities: list[str] = Field(default_factory=list)
    purpose: str | None = None


class ConversationMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime

    @field_validator("created_at", mode="before")
    @classmethod
    def attach_timezone(cls, value: datetime | str) -> datetime:
        parsed = datetime.fromisoformat(value) if isinstance(value, str) else value
        return from_campus_naive(parsed)


class RecommendationFacility(BaseModel):
    id: int
    name: str


class VenueRecommendation(BaseModel):
    venue_id: int
    venue_name: str
    category_name: str
    location: str
    capacity: int
    facilities: list[RecommendationFacility]
    start_at: datetime
    end_at: datetime
    fully_matched: bool
    match_level: Literal["FULL", "PARTIAL"]
    match_reasons: list[str]
    mismatches: list[str]
    capacity_slack: int | None = None

    @field_validator("start_at", "end_at", mode="before")
    @classmethod
    def attach_timezone(cls, value: datetime | str) -> datetime:
        if isinstance(value, str):
            return datetime.fromisoformat(value)
        return value


class ReservationDraft(BaseModel):
    venue_id: int
    venue_name: str
    category_name: str
    location: str
    facilities: list[RecommendationFacility]
    start_at: datetime
    end_at: datetime
    people_count: int
    purpose: str
    created_at: datetime
    expires_at: datetime


class SendMessageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=2000)

    @field_validator("message", mode="before")
    @classmethod
    def trim_message(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value


class CreateDraftRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    venue_id: int = Field(gt=0)


class ConversationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    last_status: str
    updated_at: datetime

    @field_validator("updated_at", mode="before")
    @classmethod
    def attach_timezone(cls, value: datetime) -> datetime:
        return from_campus_naive(value)


class ConversationResponse(BaseModel):
    conversation_id: int
    title: str
    status: str
    assistant_message: str | None = None
    messages: list[ConversationMessage] = Field(default_factory=list)
    extracted_requirements: Requirements | None = None
    missing_fields: list[str] = Field(default_factory=list)
    clarification_question: str | None = None
    recommendations: list[VenueRecommendation] = Field(default_factory=list)
    pending_draft: ReservationDraft | None = None
    created_at: datetime
    updated_at: datetime

    @field_validator("created_at", "updated_at", mode="before")
    @classmethod
    def attach_timezone(cls, value: datetime) -> datetime:
        return from_campus_naive(value)


class DraftResponse(BaseModel):
    conversation_id: int
    status: Literal["DRAFT_READY"] = "DRAFT_READY"
    assistant_message: str
    pending_draft: ReservationDraft


class ConfirmReservationResponse(BaseModel):
    conversation_id: int
    reservation_id: int
    reservation_status: str
    assistant_message: str


class CancelDraftResponse(BaseModel):
    conversation_id: int
    status: str
    assistant_message: str

