"""Database models.

Importing this package registers every model on ``Base.metadata``. Alembic
imports this package so that autogenerate can discover all tables.
"""

from app.models.facility import Facility
from app.models.notice import Notice, NoticeStatus
from app.models.review import Review
from app.models.role import Role
from app.models.reservation import (
    OCCUPYING_RESERVATION_STATUSES,
    Reservation,
    ReservationStatus,
)
from app.models.user import User, UserStatus
from app.models.venue import Venue, VenueStatus
from app.models.venue_category import CategoryStatus, VenueCategory
from app.models.venue_facility import VenueFacility

__all__ = [
    "CategoryStatus",
    "AgentConversation",
    "Facility",
    "Notice",
    "NoticeStatus",
    "Review",
    "Role",
    "Reservation",
    "ReservationStatus",
    "OCCUPYING_RESERVATION_STATUSES",
    "User",
    "UserStatus",
    "Venue",
    "VenueCategory",
    "VenueFacility",
    "VenueStatus",
]

from app.models.agent_conversation import AgentConversation
