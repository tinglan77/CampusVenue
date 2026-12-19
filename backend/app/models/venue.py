from __future__ import annotations

from datetime import datetime, time
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Time,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.facility import Facility
    from app.models.venue_category import VenueCategory
    from app.models.venue_facility import VenueFacility


class VenueStatus(str, Enum):
    OPEN = "OPEN"
    MAINTENANCE = "MAINTENANCE"
    DISABLED = "DISABLED"


class Venue(Base):
    __tablename__ = "venues"
    __table_args__ = (
        CheckConstraint("capacity > 0", name="capacity_positive"),
        CheckConstraint("open_time < close_time", name="opening_hours_valid"),
        CheckConstraint(
            "status IN ('OPEN', 'MAINTENANCE', 'DISABLED')",
            name="status_valid",
        ),
        Index("ix_venues_status_category", "status", "category_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    category_id: Mapped[int] = mapped_column(
        ForeignKey("venue_categories.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    location: Mapped[str] = mapped_column(String(100), nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    image_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=VenueStatus.OPEN.value,
        server_default=VenueStatus.OPEN.value,
    )
    open_time: Mapped[time] = mapped_column(Time, nullable=False)
    close_time: Mapped[time] = mapped_column(Time, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP"),
        onupdate=text("CURRENT_TIMESTAMP"),
    )

    category: Mapped[VenueCategory] = relationship(back_populates="venues")
    facility_links: Mapped[list[VenueFacility]] = relationship(
        back_populates="venue",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    @property
    def facilities(self) -> list[Facility]:
        links = sorted(self.facility_links, key=lambda link: link.facility_id)
        return [link.facility for link in links]

