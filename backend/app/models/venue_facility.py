from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.facility import Facility
    from app.models.venue import Venue


class VenueFacility(Base):
    __tablename__ = "venue_facilities"

    venue_id: Mapped[int] = mapped_column(
        ForeignKey("venues.id", ondelete="RESTRICT"),
        primary_key=True,
    )
    facility_id: Mapped[int] = mapped_column(
        ForeignKey("facilities.id", ondelete="RESTRICT"),
        primary_key=True,
        index=True,
    )

    venue: Mapped[Venue] = relationship(back_populates="facility_links")
    facility: Mapped[Facility] = relationship(
        back_populates="venue_links",
        lazy="joined",
    )

