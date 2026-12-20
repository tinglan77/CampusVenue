from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.password import get_password_hash
from app.models import (
    AgentConversation,
    Notice,
    Reservation,
    Review,
    Role,
    User,
    Venue,
)
from app.services import assistant_service
from app.services.demo_showcase_service import (
    cleanup_demo_showcase,
    initialize_demo_showcase,
)
from app.services.role_seed import initialize_roles


def _create_admin(session: Session) -> User:
    initialize_roles(session)
    admin_role = session.scalar(select(Role).where(Role.code == "ADMIN"))
    assert admin_role is not None
    admin = User(
        username="showcase_admin",
        password_hash=get_password_hash("AdminPass-123"),
        real_name="演示管理员",
        role=admin_role,
        status="ACTIVE",
    )
    session.add(admin)
    session.flush()
    return admin


def test_demo_showcase_populates_every_feature_and_is_idempotent(
    db_session: Session,
) -> None:
    _create_admin(db_session)

    first = initialize_demo_showcase(db_session, "DemoPass-123")
    second = initialize_demo_showcase(db_session, "DemoPass-123")

    assert first["venues_created"] == 12
    assert first["users_created"] == 5
    assert first["reservations_created"] >= 40
    assert first["reviews_created"] >= 15
    assert first["notices_created"] == 9
    assert first["conversations_created"] == 1
    assert second["users_created"] == 0
    assert second["passwords_updated"] == 0
    assert second["reservations_created"] == 0
    assert second["reviews_created"] == 0
    assert second["notices_created"] == 0
    assert second["conversations_created"] == 0

    venue_statuses = set(db_session.scalars(select(Venue.status)))
    assert venue_statuses == {"OPEN", "MAINTENANCE", "DISABLED"}
    reservation_statuses = set(db_session.scalars(select(Reservation.status)))
    assert reservation_statuses == {
        "PENDING",
        "APPROVED",
        "REJECTED",
        "CANCELLED",
        "COMPLETED",
    }
    notice_statuses = set(db_session.scalars(select(Notice.status)))
    assert notice_statuses == {"DRAFT", "PUBLISHED", "ARCHIVED"}

    primary = db_session.scalar(
        select(User).where(User.username == "demo_resident")
    )
    assert primary is not None
    personal_statuses = set(
        db_session.scalars(
            select(Reservation.status).where(Reservation.user_id == primary.id)
        )
    )
    assert personal_statuses == reservation_statuses
    assert (
        db_session.scalar(
            select(func.count())
            .select_from(Review)
            .join(Reservation, Reservation.id == Review.reservation_id)
            .where(Reservation.user_id == primary.id)
        )
        or 0
    ) >= 1

    conversations = assistant_service.list_conversations(
        db_session,
        primary.id,
        page=1,
        page_size=20,
    )
    assert conversations.total == 1
    conversation = assistant_service.get_conversation(
        db_session,
        primary.id,
        conversations.items[0].id,
    )
    assert conversation.messages
    assert conversation.extracted_requirements is not None
    assert conversation.recommendations
    assert any(item.fully_matched for item in conversation.recommendations)

    cleaned = cleanup_demo_showcase(db_session)
    assert cleaned["reservations"] == first["reservations_created"]
    assert cleaned["conversations"] == 1
    assert cleaned["notices"] == 9
    assert cleaned["users"] == 5
    assert db_session.scalar(select(func.count()).select_from(AgentConversation)) == 0
