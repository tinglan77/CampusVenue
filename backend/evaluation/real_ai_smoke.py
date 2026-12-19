"""Real-model smoke test against campus_venue_test with complete cleanup."""

from __future__ import annotations

from datetime import time
import json
import os
from pathlib import Path
import sys
import time as clock
from uuid import uuid4

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
os.environ["DB_NAME"] = "campus_venue_test"

from sqlalchemy import delete, select

from app.core.config import get_settings
from app.core.timezone import campus_now
from app.db.session import SessionLocal
from app.models import (
    AgentConversation,
    Facility,
    Reservation,
    Role,
    User,
    Venue,
    VenueCategory,
    VenueFacility,
)
from app.schemas.assistant import CreateDraftRequest, Requirements, SendMessageRequest
from app.services import assistant_service
from app.services.ai_client import OpenAICompatibleAIClient


def run_smoke() -> dict:
    settings = get_settings()
    client = OpenAICompatibleAIClient(settings)
    if settings.ai_mock_mode or not client.is_configured():
        raise RuntimeError("AI_MOCK_MODE must be false and a real key must be configured")

    suffix = uuid4().hex[:8]
    user_id = category_id = facility_id = venue_id = conversation_id = reservation_id = None
    started = clock.perf_counter()
    try:
        with SessionLocal() as session:
            if session.get_bind().url.database != "campus_venue_test":
                raise RuntimeError("Smoke test refuses to touch a non-test database")
            role = session.scalar(select(Role).where(Role.code == "USER"))
            if role is None:
                raise RuntimeError("USER role missing from test database")
            user = User(
                username=f"real-ai-smoke-{suffix}",
                password_hash="smoke-only-not-a-login-password",
                real_name="真实模型测试用户",
                role=role,
                status="ACTIVE",
            )
            category = VenueCategory(
                name=f"教室-{suffix}",
                status="ACTIVE",
                sort_order=1,
            )
            facility = Facility(name=f"白板-{suffix}")
            session.add_all([user, category, facility])
            session.flush()
            user_id, category_id, facility_id = user.id, category.id, facility.id
            venue = Venue(
                category=category,
                name=f"真实模型测试教室-{suffix}",
                location=f"真实模型楼-{suffix}",
                capacity=40,
                status="OPEN",
                open_time=time(8, 0),
                close_time=time(22, 0),
            )
            session.add(venue)
            session.flush()
            venue_id = venue.id
            session.add(VenueFacility(venue=venue, facility=facility))
            session.commit()

            user = session.get(User, user_id)
            conversation = assistant_service.create_conversation(session, user)
            conversation_id = conversation.conversation_id
            response = assistant_service.send_message(
                session,
                user,
                conversation_id,
                SendMessageRequest(
                    message="明天下午两点到四点，20个人开会，需要白板"
                ),
                now=campus_now(),
            )
            if response.status != "RECOMMENDATIONS_READY":
                raise RuntimeError(f"Real model did not produce recommendations: {response.status}")
            chosen = next(
                item
                for item in response.recommendations
                if item.venue_id == venue_id and item.fully_matched
            )
            before_count = session.query(Reservation).count()
            draft = assistant_service.create_draft(
                session,
                user,
                conversation_id,
                CreateDraftRequest(venue_id=chosen.venue_id),
                now=campus_now(),
            )
            if draft.pending_draft.venue_id != venue_id:
                raise RuntimeError("Draft venue mismatch")
            after_draft_count = session.query(Reservation).count()
            confirmed = assistant_service.confirm_draft(
                session,
                user,
                conversation_id,
                now=campus_now(),
            )
            reservation_id = confirmed.reservation_id
            reservation = session.get(Reservation, reservation_id)
            return {
                "ok": True,
                "model": settings.ai_model,
                "ai_mock_mode": settings.ai_mock_mode,
                "status_after_message": response.status,
                "recommended_venue_id": chosen.venue_id,
                "reservation_count_before_confirm": before_count - (
                    1 if after_draft_count > before_count else 0
                ),
                "reservation_count_after_draft": after_draft_count,
                "confirmed_reservation_id": reservation_id,
                "confirmed_status": reservation.status,
                "elapsed_ms": round((clock.perf_counter() - started) * 1000, 1),
            }
    finally:
        with SessionLocal() as session:
            if conversation_id:
                session.execute(
                    delete(AgentConversation).where(AgentConversation.id == conversation_id)
                )
            if user_id:
                session.execute(delete(Reservation).where(Reservation.user_id == user_id))
            if venue_id:
                session.execute(
                    delete(VenueFacility).where(VenueFacility.venue_id == venue_id)
                )
                session.execute(delete(Venue).where(Venue.id == venue_id))
            if facility_id:
                session.execute(delete(Facility).where(Facility.id == facility_id))
            if category_id:
                session.execute(
                    delete(VenueCategory).where(VenueCategory.id == category_id)
                )
            if user_id:
                session.execute(delete(User).where(User.id == user_id))
            session.commit()


if __name__ == "__main__":
    print(json.dumps(run_smoke(), ensure_ascii=False, indent=2))

