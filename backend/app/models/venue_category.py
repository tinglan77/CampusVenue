from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.venue import Venue


class CategoryStatus(str, Enum):
    ACTIVE = "ACTIVE"
    DISABLED = "DISABLED"


class VenueCategory(Base):
    __tablename__ = "venue_categories"
    __table_args__ = (
        CheckConstraint("sort_order >= 0", name="sort_order_nonnegative"),
        CheckConstraint(
            "status IN ('ACTIVE', 'DISABLED')",
            name="status_valid",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    sort_order: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=CategoryStatus.ACTIVE.value,
        server_default=CategoryStatus.ACTIVE.value,
    )

    venues: Mapped[list[Venue]] = relationship(back_populates="category")

