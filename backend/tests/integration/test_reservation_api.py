from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
import threading
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select

from app.core.password import get_password_hash
from app.core.timezone import CAMPUS_TIMEZONE, campus_now
from app.core.tokens import create_access_token
from app.db.session import SessionLocal
from app.main import app
from app.models import (
    Facility,
    Reservation,
    ReservationStatus,
    Role,
    User,
    Venue,
    VenueCategory,
    VenueFacility,
    VenueStatus,
)
from app.models.venue_category import CategoryStatus
from app.services import reservation_service
from app.schemas.reservation import ReservationCreate

pytestmark = pytest.mark.mysql

TEST_PASSWORD = "Reservation-Test-Password-2026!"


@dataclass(frozen=True)
class ReservationWorld:
    suffix: str
    user_a_id: int
    user_b_id: int
    admin_id: int
    second_admin_id: int
    venue_a_id: int
    venue_b_id: int
    maintenance_venue_id: int
    disabled_venue_id: int
    disabled_category_venue_id: int
    facility_id: int

    @staticmethod
    def headers(user_id: int) -> dict[str, str]:
        return {"Authorization": f"Bearer {create_access_token(user_id)}"}


@pytest.fixture(scope="module")
def test_password_hash() -> str:
    return get_password_hash(TEST_PASSWORD)


@pytest.fixture
def world(test_password_hash: str):
    suffix = uuid4().hex[:8]
    user_ids: list[int] = []
    venue_ids: list[int] = []
    facility_ids: list[int] = []
    category_ids: list[int] = []
    with SessionLocal() as session:
        roles = {
            role.code: role
            for role in session.scalars(
                select(Role).where(Role.code.in_(("USER", "ADMIN")))
            )
        }
        for code, name in (("USER", "普通用户"), ("ADMIN", "管理员")):
            if code not in roles:
                roles[code] = Role(code=code, name=name)
                session.add(roles[code])
        session.flush()

        category_active = VenueCategory(
            name=f"预约测试分类-{suffix}",
            status=CategoryStatus.ACTIVE.value,
            sort_order=1,
        )
        category_disabled = VenueCategory(
            name=f"停用分类-{suffix}",
            status=CategoryStatus.DISABLED.value,
            sort_order=2,
        )
        session.add_all([category_active, category_disabled])
        session.flush()
        category_ids.extend([category_active.id, category_disabled.id])

        def add_user(username: str, role: Role) -> User:
            user = User(
                username=f"{username}-{suffix}",
                password_hash=test_password_hash,
                role=role,
                status="ACTIVE",
            )
            session.add(user)
            session.flush()
            user_ids.append(user.id)
            return user

        user_a = add_user("reservation_a", roles["USER"])
        user_b = add_user("reservation_b", roles["USER"])
        admin = add_user("reservation_admin", roles["ADMIN"])
        second_admin = add_user("reservation_admin_second", roles["ADMIN"])

        def add_venue(
            name: str,
            category: VenueCategory,
            status: str = VenueStatus.OPEN.value,
        ) -> Venue:
            venue = Venue(
                category=category,
                name=f"{name}-{suffix}",
                location=f"测试楼-{suffix}",
                capacity=20,
                description="预约集成测试场地",
                status=status,
                open_time=time(8, 0),
                close_time=time(22, 0),
            )
            session.add(venue)
            session.flush()
            venue_ids.append(venue.id)
            return venue

        venue_a = add_venue("预约场地A", category_active)
        venue_b = add_venue("预约场地B", category_active)
        maintenance = add_venue(
            "维护场地",
            category_active,
            VenueStatus.MAINTENANCE.value,
        )
        disabled = add_venue(
            "停用场地",
            category_active,
            VenueStatus.DISABLED.value,
        )
        disabled_category_venue = add_venue(
            "分类停用场地",
            category_disabled,
        )
        facility = Facility(
            name=f"预约测试投影仪-{suffix}",
            description="审核详情测试设施",
        )
        session.add(facility)
        session.flush()
        facility_ids.append(facility.id)
        session.add(VenueFacility(venue=venue_a, facility=facility))
        session.commit()
        result = ReservationWorld(
            suffix=suffix,
            user_a_id=user_a.id,
            user_b_id=user_b.id,
            admin_id=admin.id,
            second_admin_id=second_admin.id,
            venue_a_id=venue_a.id,
            venue_b_id=venue_b.id,
            maintenance_venue_id=maintenance.id,
            disabled_venue_id=disabled.id,
            disabled_category_venue_id=disabled_category_venue.id,
            facility_id=facility.id,
        )

    try:
        yield result
    finally:
        with SessionLocal() as session:
            session.execute(
                delete(Reservation).where(
                    (Reservation.user_id.in_(user_ids))
                    | (Reservation.venue_id.in_(venue_ids))
                )
            )
            session.execute(
                delete(VenueFacility).where(
                    VenueFacility.venue_id.in_(venue_ids)
                )
            )
            session.execute(delete(Venue).where(Venue.id.in_(venue_ids)))
            session.execute(delete(Facility).where(Facility.id.in_(facility_ids)))
            session.execute(
                delete(VenueCategory).where(VenueCategory.id.in_(category_ids))
            )
            session.execute(delete(User).where(User.id.in_(user_ids)))
            session.commit()


@pytest.fixture
def client() -> TestClient:
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


def _future_day(offset: int = 3) -> date:
    return campus_now().date() + timedelta(days=offset)


def _at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute)).replace(
        tzinfo=CAMPUS_TIMEZONE
    )


def _payload(
    day: date,
    *,
    start_hour: int = 9,
    end_hour: int = 10,
    people_count: int = 10,
    purpose: str = "课程研讨",
) -> dict:
    return {
        "start_at": _at(day, start_hour).isoformat(),
        "end_at": _at(day, end_hour).isoformat(),
        "people_count": people_count,
        "purpose": purpose,
    }


def _seed_reservation(
    world: ReservationWorld,
    *,
    user_id: int,
    venue_id: int,
    day: date,
    start_hour: int,
    end_hour: int,
    status: str,
    purpose: str = "测试占用",
) -> int:
    with SessionLocal() as session:
        reservation = Reservation(
            user_id=user_id,
            venue_id=venue_id,
            start_at=_at(day, start_hour).replace(tzinfo=None),
            end_at=_at(day, end_hour).replace(tzinfo=None),
            people_count=5,
            purpose=purpose,
            status=status,
        )
        session.add(reservation)
        session.commit()
        return reservation.id


def test_create_reservation_persists_pending_server_fields_and_campus_time(
    client: TestClient,
    world: ReservationWorld,
) -> None:
    day = _future_day()
    response = client.post(
        f"/api/v1/venues/{world.venue_a_id}/reservations",
        json=_payload(day),
        headers=world.headers(world.user_a_id),
    )

    assert response.status_code == 201
    body = response.json()
    assert body["user_id"] == world.user_a_id
    assert body["venue_id"] == world.venue_a_id
    assert body["status"] == ReservationStatus.PENDING.value
    assert body["start_at"].endswith("+08:00")
    assert body["end_at"].endswith("+08:00")
    assert body["venue"]["name"].startswith("预约场地A-")
    assert "password_hash" not in response.text
    assert "password" not in body

    with SessionLocal() as session:
        stored = session.get(Reservation, body["id"])
        assert stored is not None
        assert stored.start_at.tzinfo is None
        assert stored.start_at == _at(day, 9).replace(tzinfo=None)


@pytest.mark.parametrize(
    "extra",
    [
        {"user_id": 999},
        {"status": "APPROVED"},
        {"reviewed_by": 1},
        {"review_comment": "伪造"},
    ],
)
def test_create_rejects_client_controlled_fields(
    extra: dict,
    client: TestClient,
    world: ReservationWorld,
) -> None:
    payload = _payload(_future_day())
    payload.update(extra)

    response = client.post(
        f"/api/v1/venues/{world.venue_a_id}/reservations",
        json=payload,
        headers=world.headers(world.user_a_id),
    )

    assert response.status_code == 400


def test_create_rejects_naive_datetime_and_missing_login(
    client: TestClient,
    world: ReservationWorld,
) -> None:
    day = _future_day()
    payload = _payload(day)
    payload["start_at"] = _at(day, 9).replace(tzinfo=None).isoformat()

    naive = client.post(
        f"/api/v1/venues/{world.venue_a_id}/reservations",
        json=payload,
        headers=world.headers(world.user_a_id),
    )
    anonymous = client.post(
        f"/api/v1/venues/{world.venue_a_id}/reservations",
        json=_payload(day),
    )

    assert naive.status_code == 400
    assert anonymous.status_code == 401


@pytest.mark.parametrize(
    ("venue_attribute", "expected"),
    [
        ("maintenance_venue_id", 409),
        ("disabled_venue_id", 409),
        ("disabled_category_venue_id", 409),
    ],
)
def test_unavailable_venues_cannot_be_reserved(
    venue_attribute: str,
    expected: int,
    client: TestClient,
    world: ReservationWorld,
) -> None:
    response = client.post(
        f"/api/v1/venues/{getattr(world, venue_attribute)}/reservations",
        json=_payload(_future_day()),
        headers=world.headers(world.user_a_id),
    )
    assert response.status_code == expected


def test_create_rejects_invalid_rules_without_hiding_errors(
    client: TestClient,
    world: ReservationWorld,
) -> None:
    day = _future_day()
    headers = world.headers(world.user_a_id)
    url = f"/api/v1/venues/{world.venue_a_id}/reservations"

    assert client.post(url, json=_payload(day, people_count=0), headers=headers).status_code == 400
    assert client.post(url, json=_payload(day, people_count=21), headers=headers).status_code == 400
    assert client.post(url, json=_payload(day, start_hour=10, end_hour=9), headers=headers).status_code == 400
    assert client.post(url, json=_payload(day, start_hour=7, end_hour=9), headers=headers).status_code == 400
    assert client.post(url, json=_payload(day, start_hour=21, end_hour=23), headers=headers).status_code == 400

    cross_day = _payload(day)
    cross_day["end_at"] = _at(day + timedelta(days=1), 1).isoformat()
    assert client.post(url, json=cross_day, headers=headers).status_code == 400

    past = campus_now() - timedelta(hours=1)
    past_payload = {
        "start_at": past.isoformat(),
        "end_at": (past + timedelta(minutes=30)).isoformat(),
        "people_count": 2,
        "purpose": "过去预约",
    }
    assert client.post(url, json=past_payload, headers=headers).status_code == 400
    assert client.post(
        "/api/v1/venues/2147483647/reservations",
        json=_payload(day),
        headers=headers,
    ).status_code == 404


@pytest.mark.parametrize(
    ("existing_start", "existing_end", "new_start", "new_end", "expected"),
    [
        (9, 10, 9, 10, 409),
        (9, 11, 10, 12, 409),
        (9, 10, 10, 11, 201),
    ],
)
def test_overlap_boundaries_and_same_venue_conflicts(
    existing_start: int,
    existing_end: int,
    new_start: int,
    new_end: int,
    expected: int,
    client: TestClient,
    world: ReservationWorld,
) -> None:
    day = _future_day()
    _seed_reservation(
        world,
        user_id=world.user_a_id,
        venue_id=world.venue_a_id,
        day=day,
        start_hour=existing_start,
        end_hour=existing_end,
        status=ReservationStatus.PENDING.value,
    )

    response = client.post(
        f"/api/v1/venues/{world.venue_a_id}/reservations",
        json=_payload(day, start_hour=new_start, end_hour=new_end),
        headers=world.headers(world.user_b_id),
    )
    assert response.status_code == expected


def test_different_venues_can_use_the_same_time(
    client: TestClient,
    world: ReservationWorld,
) -> None:
    day = _future_day()
    _seed_reservation(
        world,
        user_id=world.user_a_id,
        venue_id=world.venue_a_id,
        day=day,
        start_hour=9,
        end_hour=10,
        status=ReservationStatus.PENDING.value,
    )
    response = client.post(
        f"/api/v1/venues/{world.venue_b_id}/reservations",
        json=_payload(day),
        headers=world.headers(world.user_b_id),
    )
    assert response.status_code == 201


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (ReservationStatus.PENDING.value, 409),
        (ReservationStatus.APPROVED.value, 409),
        (ReservationStatus.REJECTED.value, 201),
        (ReservationStatus.CANCELLED.value, 201),
        (ReservationStatus.COMPLETED.value, 201),
    ],
)
def test_only_pending_and_approved_occupy_time(
    status: str,
    expected: int,
    client: TestClient,
    world: ReservationWorld,
) -> None:
    day = _future_day()
    _seed_reservation(
        world,
        user_id=world.user_a_id,
        venue_id=world.venue_a_id,
        day=day,
        start_hour=9,
        end_hour=10,
        status=status,
    )
    response = client.post(
        f"/api/v1/venues/{world.venue_a_id}/reservations",
        json=_payload(day),
        headers=world.headers(world.user_b_id),
    )
    assert response.status_code == expected


def test_availability_calculates_merged_intervals_without_private_data(
    client: TestClient,
    world: ReservationWorld,
) -> None:
    day = _future_day()
    _seed_reservation(
        world,
        user_id=world.user_a_id,
        venue_id=world.venue_a_id,
        day=day,
        start_hour=9,
        end_hour=10,
        status=ReservationStatus.PENDING.value,
    )
    _seed_reservation(
        world,
        user_id=world.user_b_id,
        venue_id=world.venue_a_id,
        day=day,
        start_hour=11,
        end_hour=12,
        status=ReservationStatus.APPROVED.value,
    )
    _seed_reservation(
        world,
        user_id=world.user_a_id,
        venue_id=world.venue_a_id,
        day=day,
        start_hour=12,
        end_hour=13,
        status=ReservationStatus.APPROVED.value,
    )
    _seed_reservation(
        world,
        user_id=world.user_b_id,
        venue_id=world.venue_a_id,
        day=day,
        start_hour=10,
        end_hour=11,
        status=ReservationStatus.CANCELLED.value,
    )

    response = client.get(
        f"/api/v1/venues/{world.venue_a_id}/availability",
        params={"date": day.isoformat()},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["venue_id"] == world.venue_a_id
    assert body["open_time"] == "08:00:00"
    assert body["close_time"] == "22:00:00"
    assert [
        (item["start_at"][11:16], item["end_at"][11:16])
        for item in body["occupied"]
    ] == [("09:00", "10:00"), ("11:00", "13:00")]
    assert [
        (item["start_at"][11:16], item["end_at"][11:16])
        for item in body["available"]
    ] == [("08:00", "09:00"), ("10:00", "11:00"), ("13:00", "22:00")]
    assert "purpose" not in response.text
    assert "username" not in response.text
    assert "student_no" not in response.text


def test_availability_no_bookings_returns_full_hours_and_rejects_unavailable(
    client: TestClient,
    world: ReservationWorld,
) -> None:
    day = _future_day()
    response = client.get(
        f"/api/v1/venues/{world.venue_a_id}/availability",
        params={"date": day.isoformat()},
    )
    assert response.status_code == 200
    assert len(response.json()["available"]) == 1
    assert response.json()["occupied"] == []

    unavailable = client.get(
        f"/api/v1/venues/{world.maintenance_venue_id}/availability",
        params={"date": day.isoformat()},
    )
    past = client.get(
        f"/api/v1/venues/{world.venue_a_id}/availability",
        params={"date": (campus_now().date() - timedelta(days=1)).isoformat()},
    )
    assert unavailable.status_code == 409
    assert past.status_code == 400


def test_my_reservations_are_owned_paginated_filterable_and_hide_others(
    client: TestClient,
    world: ReservationWorld,
) -> None:
    day_one = _future_day(4)
    day_two = _future_day(5)
    first_id = _seed_reservation(
        world,
        user_id=world.user_a_id,
        venue_id=world.venue_a_id,
        day=day_one,
        start_hour=9,
        end_hour=10,
        status=ReservationStatus.PENDING.value,
        purpose="A 的预约一",
    )
    _seed_reservation(
        world,
        user_id=world.user_a_id,
        venue_id=world.venue_b_id,
        day=day_two,
        start_hour=14,
        end_hour=15,
        status=ReservationStatus.APPROVED.value,
        purpose="A 的预约二",
    )
    other_id = _seed_reservation(
        world,
        user_id=world.user_b_id,
        venue_id=world.venue_a_id,
        day=day_one,
        start_hour=16,
        end_hour=17,
        status=ReservationStatus.PENDING.value,
        purpose="B 的隐私预约",
    )
    headers = world.headers(world.user_a_id)

    page_one = client.get(
        "/api/v1/reservations",
        params={"page": 1, "page_size": 1, "user_id": world.user_b_id},
        headers=headers,
    )
    assert page_one.status_code == 200
    assert page_one.json()["total"] == 2
    assert page_one.json()["total_pages"] == 2
    assert all(
        item["user_id"] == world.user_a_id
        for item in client.get("/api/v1/reservations", headers=headers).json()["items"]
    )

    filtered = client.get(
        "/api/v1/reservations",
        params={"status": "APPROVED"},
        headers=headers,
    )
    assert [item["purpose"] for item in filtered.json()["items"]] == ["A 的预约二"]

    ranged = client.get(
        "/api/v1/reservations",
        params={"date_from": day_one.isoformat(), "date_to": day_one.isoformat()},
        headers=headers,
    )
    assert [item["id"] for item in ranged.json()["items"]] == [first_id]
    assert client.get(
        f"/api/v1/reservations/{first_id}",
        headers=headers,
    ).status_code == 200
    assert client.get(
        f"/api/v1/reservations/{other_id}",
        headers=headers,
    ).status_code == 404
    assert "B 的隐私预约" not in ranged.text


def test_cancel_pending_and_approved_restores_availability(
    client: TestClient,
    world: ReservationWorld,
) -> None:
    day = _future_day(6)
    pending_id = _seed_reservation(
        world,
        user_id=world.user_a_id,
        venue_id=world.venue_a_id,
        day=day,
        start_hour=9,
        end_hour=10,
        status=ReservationStatus.PENDING.value,
    )
    approved_id = _seed_reservation(
        world,
        user_id=world.user_b_id,
        venue_id=world.venue_b_id,
        day=day,
        start_hour=9,
        end_hour=10,
        status=ReservationStatus.APPROVED.value,
    )

    cancelled = client.post(
        f"/api/v1/reservations/{pending_id}/cancel",
        json={"cancel_reason": "课程调整"},
        headers=world.headers(world.user_a_id),
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"
    assert cancelled.json()["cancel_reason"] == "课程调整"

    availability = client.get(
        f"/api/v1/venues/{world.venue_a_id}/availability",
        params={"date": day.isoformat()},
    )
    assert len(availability.json()["available"]) == 1
    assert client.post(
        f"/api/v1/reservations/{approved_id}/cancel",
        headers=world.headers(world.user_b_id),
    ).json()["status"] == "CANCELLED"


def test_cancel_rejects_other_owner_invalid_states_started_and_repeat(
    client: TestClient,
    world: ReservationWorld,
) -> None:
    day = _future_day(7)
    pending_id = _seed_reservation(
        world,
        user_id=world.user_a_id,
        venue_id=world.venue_a_id,
        day=day,
        start_hour=9,
        end_hour=10,
        status=ReservationStatus.PENDING.value,
    )
    assert client.post(
        f"/api/v1/reservations/{pending_id}/cancel",
        headers=world.headers(world.user_b_id),
    ).status_code == 404
    assert client.post(
        f"/api/v1/reservations/{pending_id}/cancel",
        headers=world.headers(world.user_a_id),
    ).status_code == 200
    assert client.post(
        f"/api/v1/reservations/{pending_id}/cancel",
        headers=world.headers(world.user_a_id),
    ).status_code == 409

    for status in (
        ReservationStatus.REJECTED.value,
        ReservationStatus.COMPLETED.value,
    ):
        reservation_id = _seed_reservation(
            world,
            user_id=world.user_a_id,
            venue_id=world.venue_a_id,
            day=day,
            start_hour=11,
            end_hour=12,
            status=status,
        )
        assert client.post(
            f"/api/v1/reservations/{reservation_id}/cancel",
            headers=world.headers(world.user_a_id),
        ).status_code == 409

    started_at = campus_now().replace(microsecond=0) - timedelta(minutes=30)
    with SessionLocal() as session:
        started = Reservation(
            user_id=world.user_a_id,
            venue_id=world.venue_a_id,
            start_at=started_at.replace(tzinfo=None),
            end_at=(started_at + timedelta(hours=1)).replace(tzinfo=None),
            people_count=2,
            purpose="已经开始",
            status=ReservationStatus.PENDING.value,
        )
        session.add(started)
        session.commit()
        started_id = started.id
    assert client.post(
        f"/api/v1/reservations/{started_id}/cancel",
        headers=world.headers(world.user_a_id),
    ).status_code == 409


def test_two_real_requests_competing_for_same_venue_produce_one_success(
    world: ReservationWorld,
) -> None:
    day = _future_day(20)
    barrier = threading.Barrier(2)

    def submit(user_id: int) -> int:
        with TestClient(app, raise_server_exceptions=False) as thread_client:
            barrier.wait(timeout=5)
            response = thread_client.post(
                f"/api/v1/venues/{world.venue_a_id}/reservations",
                json=_payload(day),
                headers=world.headers(user_id),
            )
            return response.status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        statuses = list(
            executor.map(
                submit,
                [world.user_a_id, world.user_b_id],
            )
        )

    assert sorted(statuses) == [201, 409]
    with SessionLocal() as session:
        count = session.scalar(
            select(func.count())
            .select_from(Reservation)
            .where(
                Reservation.venue_id == world.venue_a_id,
                Reservation.status.in_(("PENDING", "APPROVED")),
                Reservation.start_at < _at(day, 10).replace(tzinfo=None),
                Reservation.end_at > _at(day, 9).replace(tzinfo=None),
            )
        )
    assert count == 1


def test_different_venue_lock_does_not_block_another_venue(
    world: ReservationWorld,
) -> None:
    day = _future_day(21)
    holder = SessionLocal()
    holder.scalar(
        select(Venue)
        .where(Venue.id == world.venue_a_id)
        .with_for_update()
    )

    def book_second_venue() -> int:
        with SessionLocal() as session:
            user = session.get(User, world.user_b_id)
            assert user is not None
            created = reservation_service.create_reservation(
                session,
                user,
                world.venue_b_id,
                ReservationCreate(**_payload(day)),
                now=campus_now(),
            )
            return created.id

    try:
        with ThreadPoolExecutor(max_workers=1) as executor:
            reservation_id = executor.submit(book_second_venue).result(timeout=5)
    finally:
        holder.rollback()
        holder.close()

    assert reservation_id > 0
    with SessionLocal() as session:
        created = session.get(Reservation, reservation_id)
        assert created is not None
        assert created.venue_id == world.venue_b_id


def test_two_concurrent_cancel_requests_only_allow_one_transition(
    world: ReservationWorld,
) -> None:
    day = _future_day(22)
    reservation_id = _seed_reservation(
        world,
        user_id=world.user_a_id,
        venue_id=world.venue_a_id,
        day=day,
        start_hour=9,
        end_hour=10,
        status=ReservationStatus.PENDING.value,
    )
    barrier = threading.Barrier(2)

    def cancel() -> int:
        with TestClient(app, raise_server_exceptions=False) as thread_client:
            barrier.wait(timeout=5)
            return thread_client.post(
                f"/api/v1/reservations/{reservation_id}/cancel",
                headers=world.headers(world.user_a_id),
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        statuses = list(executor.map(lambda _: cancel(), range(2)))

    assert sorted(statuses) == [200, 409]
    with SessionLocal() as session:
        stored = session.get(Reservation, reservation_id)
        assert stored is not None
        assert stored.status == ReservationStatus.CANCELLED.value


def test_admin_review_endpoints_enforce_authentication_and_role(
    client: TestClient,
    world: ReservationWorld,
) -> None:
    url = "/api/v1/admin/reservations"
    assert client.get(url).status_code == 401
    assert client.get(url, headers=world.headers(world.user_a_id)).status_code == 403
    assert client.get(
        f"{url}/999999",
        headers=world.headers(world.user_a_id),
    ).status_code == 403
    assert client.post(
        f"{url}/999999/approve",
        headers=world.headers(world.user_a_id),
    ).status_code == 403
    assert client.post(
        f"{url}/999999/reject",
        json={"review_comment": "无权拒绝"},
        headers=world.headers(world.user_a_id),
    ).status_code == 403


def test_admin_list_defaults_pending_and_supports_filters_pagination_privacy(
    client: TestClient,
    world: ReservationWorld,
) -> None:
    day_one = _future_day(8)
    day_two = _future_day(9)
    pending_id = _seed_reservation(
        world,
        user_id=world.user_a_id,
        venue_id=world.venue_a_id,
        day=day_one,
        start_hour=9,
        end_hour=10,
        status=ReservationStatus.PENDING.value,
        purpose="待审核预约",
    )
    _seed_reservation(
        world,
        user_id=world.user_a_id,
        venue_id=world.venue_b_id,
        day=day_two,
        start_hour=10,
        end_hour=11,
        status=ReservationStatus.APPROVED.value,
    )
    _seed_reservation(
        world,
        user_id=world.user_b_id,
        venue_id=world.venue_a_id,
        day=day_one,
        start_hour=12,
        end_hour=13,
        status=ReservationStatus.REJECTED.value,
    )
    _seed_reservation(
        world,
        user_id=world.user_b_id,
        venue_id=world.venue_b_id,
        day=day_two,
        start_hour=14,
        end_hour=15,
        status=ReservationStatus.COMPLETED.value,
    )
    headers = world.headers(world.admin_id)

    default_list = client.get("/api/v1/admin/reservations", headers=headers)
    assert default_list.status_code == 200
    assert default_list.json()["total"] == 1
    assert default_list.json()["items"][0]["id"] == pending_id

    all_page = client.get(
        "/api/v1/admin/reservations",
        params={"status": "ALL", "page_size": 2},
        headers=headers,
    )
    assert all_page.json()["total"] == 4
    assert all_page.json()["total_pages"] == 2
    assert all_page.json()["items"][0]["status"] == "PENDING"

    approved = client.get(
        "/api/v1/admin/reservations",
        params={"status": "APPROVED"},
        headers=headers,
    )
    assert approved.json()["total"] == 1
    assert approved.json()["items"][0]["status"] == "APPROVED"

    keyword = client.get(
        "/api/v1/admin/reservations",
        params={"status": "ALL", "keyword": f"reservation_a-{world.suffix}"},
        headers=headers,
    )
    assert keyword.json()["total"] == 2
    assert all(
        item["applicant"]["username"].startswith("reservation_a-")
        for item in keyword.json()["items"]
    )

    venue_filter = client.get(
        "/api/v1/admin/reservations",
        params={"status": "ALL", "venue_id": world.venue_a_id},
        headers=headers,
    )
    assert venue_filter.json()["total"] == 2

    with SessionLocal() as session:
        category_id = session.scalar(
            select(Venue.category_id).where(Venue.id == world.venue_a_id)
        )
    category_filter = client.get(
        "/api/v1/admin/reservations",
        params={"status": "ALL", "category_id": category_id},
        headers=headers,
    )
    assert category_filter.json()["total"] == 4

    date_filter = client.get(
        "/api/v1/admin/reservations",
        params={
            "status": "ALL",
            "date_from": day_one.isoformat(),
            "date_to": day_one.isoformat(),
        },
        headers=headers,
    )
    assert date_filter.json()["total"] == 2
    assert all(
        item["start_at"].startswith(day_one.isoformat())
        for item in date_filter.json()["items"]
    )

    first_page = client.get(
        "/api/v1/admin/reservations",
        params={"status": "ALL", "page": 1, "page_size": 2},
        headers=headers,
    ).json()
    second_page = client.get(
        "/api/v1/admin/reservations",
        params={"status": "ALL", "page": 2, "page_size": 2},
        headers=headers,
    ).json()
    assert {item["id"] for item in first_page["items"]}.isdisjoint(
        {item["id"] for item in second_page["items"]}
    )

    response_text = all_page.text
    assert '"email"' not in response_text
    assert '"phone"' not in response_text
    assert '"password_hash"' not in response_text
    assert client.get(
        "/api/v1/admin/reservations",
        params={"status": "ALL", "sort_by": "status; DROP TABLE reservations"},
        headers=headers,
    ).status_code == 400


def test_admin_detail_includes_applicant_venue_facility_and_review_information(
    client: TestClient,
    world: ReservationWorld,
) -> None:
    day = _future_day(10)
    reservation_id = _seed_reservation(
        world,
        user_id=world.user_a_id,
        venue_id=world.venue_a_id,
        day=day,
        start_hour=9,
        end_hour=10,
        status=ReservationStatus.APPROVED.value,
        purpose="审核详情",
    )
    with SessionLocal() as session:
        reservation = session.get(Reservation, reservation_id)
        reservation.reviewed_by = world.admin_id
        reservation.reviewed_at = _at(day, 8).replace(tzinfo=None)
        reservation.review_comment = "资料完整，同意使用"
        session.commit()

    response = client.get(
        f"/api/v1/admin/reservations/{reservation_id}",
        headers=world.headers(world.admin_id),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["applicant"]["id"] == world.user_a_id
    assert body["applicant"]["username"].startswith("reservation_a-")
    assert body["venue"]["category"]["name"].startswith("预约测试分类-")
    assert body["venue"]["facilities"][0]["id"] == world.facility_id
    assert body["reviewer"]["id"] == world.admin_id
    assert body["reviewed_at"].endswith("+08:00")
    assert body["review_comment"] == "资料完整，同意使用"
    assert "password_hash" not in response.text
    assert '"email"' not in response.text
    assert client.get(
        "/api/v1/admin/reservations/2147483647",
        headers=world.headers(world.admin_id),
    ).status_code == 404


def test_approve_records_reviewer_time_comment_and_keeps_time_occupied(
    client: TestClient,
    world: ReservationWorld,
) -> None:
    day = _future_day(11)
    reservation_id = _seed_reservation(
        world,
        user_id=world.user_a_id,
        venue_id=world.venue_a_id,
        day=day,
        start_hour=9,
        end_hour=10,
        status=ReservationStatus.PENDING.value,
    )

    response = client.post(
        f"/api/v1/admin/reservations/{reservation_id}/approve",
        json={"review_comment": "场地与时间符合要求"},
        headers=world.headers(world.admin_id),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "APPROVED"
    assert body["reviewer"]["id"] == world.admin_id
    assert body["reviewed_at"].endswith("+08:00")
    assert body["review_comment"] == "场地与时间符合要求"

    owner_detail = client.get(
        f"/api/v1/reservations/{reservation_id}",
        headers=world.headers(world.user_a_id),
    )
    assert owner_detail.json()["status"] == "APPROVED"
    assert owner_detail.json()["review_comment"] == "场地与时间符合要求"
    assert "reviewer" not in owner_detail.json()

    availability = client.get(
        f"/api/v1/venues/{world.venue_a_id}/availability",
        params={"date": day.isoformat()},
    ).json()
    assert any(
        item["start_at"][11:16] == "09:00" and item["end_at"][11:16] == "10:00"
        for item in availability["occupied"]
    )
    competing = client.post(
        f"/api/v1/venues/{world.venue_a_id}/reservations",
        json=_payload(day),
        headers=world.headers(world.user_b_id),
    )
    assert competing.status_code == 409

    empty_comment = client.post(
        f"/api/v1/admin/reservations/{reservation_id}/approve",
        headers=world.headers(world.admin_id),
    )
    assert empty_comment.status_code == 409
    assert client.post(
        "/api/v1/admin/reservations/2147483647/approve",
        headers=world.headers(world.admin_id),
    ).status_code == 404


def test_reject_requires_reason_and_releases_time_for_new_booking(
    client: TestClient,
    world: ReservationWorld,
) -> None:
    day = _future_day(12)
    reservation_id = _seed_reservation(
        world,
        user_id=world.user_a_id,
        venue_id=world.venue_a_id,
        day=day,
        start_hour=9,
        end_hour=10,
        status=ReservationStatus.PENDING.value,
    )
    url = f"/api/v1/admin/reservations/{reservation_id}/reject"
    headers = world.headers(world.admin_id)

    assert client.post(url, json={}, headers=headers).status_code == 400
    assert client.post(url, json={"review_comment": "   "}, headers=headers).status_code == 400
    response = client.post(
        url,
        json={"review_comment": "时段需用于学校统一活动"},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["status"] == "REJECTED"
    assert response.json()["reviewer"]["id"] == world.admin_id
    assert response.json()["review_comment"] == "时段需用于学校统一活动"

    owner_detail = client.get(
        f"/api/v1/reservations/{reservation_id}",
        headers=world.headers(world.user_a_id),
    ).json()
    assert owner_detail["status"] == "REJECTED"
    assert owner_detail["review_comment"] == "时段需用于学校统一活动"

    availability = client.get(
        f"/api/v1/venues/{world.venue_a_id}/availability",
        params={"date": day.isoformat()},
    ).json()
    assert availability["occupied"] == []
    replacement = client.post(
        f"/api/v1/venues/{world.venue_a_id}/reservations",
        json=_payload(day),
        headers=world.headers(world.user_b_id),
    )
    assert replacement.status_code == 201
    assert client.post(url, json={"review_comment": "重复拒绝"}, headers=headers).status_code == 409


@pytest.mark.parametrize(
    "existing_status",
    [
        ReservationStatus.APPROVED.value,
        ReservationStatus.REJECTED.value,
        ReservationStatus.CANCELLED.value,
        ReservationStatus.COMPLETED.value,
    ],
)
def test_non_pending_reservation_cannot_be_approved_or_rejected(
    existing_status: str,
    client: TestClient,
    world: ReservationWorld,
) -> None:
    day = _future_day(13)
    reservation_id = _seed_reservation(
        world,
        user_id=world.user_a_id,
        venue_id=world.venue_a_id,
        day=day,
        start_hour=9,
        end_hour=10,
        status=existing_status,
    )
    headers = world.headers(world.admin_id)
    assert client.post(
        f"/api/v1/admin/reservations/{reservation_id}/approve",
        headers=headers,
    ).status_code == 409
    assert client.post(
        f"/api/v1/admin/reservations/{reservation_id}/reject",
        json={"review_comment": "非法重复审核"},
        headers=headers,
    ).status_code == 409


@pytest.mark.parametrize(
    "condition",
    [
        "venue_maintenance",
        "venue_disabled",
        "category_disabled",
        "capacity",
        "opening_hours",
    ],
)
def test_approval_checks_current_venue_conditions_and_rolls_back(
    condition: str,
    client: TestClient,
    world: ReservationWorld,
) -> None:
    day = _future_day(14)
    reservation_id = _seed_reservation(
        world,
        user_id=world.user_a_id,
        venue_id=world.venue_a_id,
        day=day,
        start_hour=9,
        end_hour=10,
        status=ReservationStatus.PENDING.value,
    )
    with SessionLocal() as session:
        venue = session.get(Venue, world.venue_a_id)
        category = session.get(VenueCategory, venue.category_id)
        if condition == "venue_maintenance":
            venue.status = VenueStatus.MAINTENANCE.value
        elif condition == "venue_disabled":
            venue.status = VenueStatus.DISABLED.value
        elif condition == "category_disabled":
            category.status = CategoryStatus.DISABLED.value
        elif condition == "capacity":
            venue.capacity = 4
        else:
            venue.open_time = time(10, 0)
        session.commit()

    response = client.post(
        f"/api/v1/admin/reservations/{reservation_id}/approve",
        headers=world.headers(world.admin_id),
    )
    assert response.status_code == 409
    detail = client.get(
        f"/api/v1/admin/reservations/{reservation_id}",
        headers=world.headers(world.admin_id),
    ).json()
    assert detail["status"] == "PENDING"
    assert detail["reviewer"] is None
    assert detail["reviewed_at"] is None
    assert detail["review_comment"] is None


def test_approval_rejects_started_and_can_retry_after_condition_is_fixed(
    client: TestClient,
    world: ReservationWorld,
) -> None:
    started_at = campus_now().replace(microsecond=0) - timedelta(minutes=30)
    with SessionLocal() as session:
        started = Reservation(
            user_id=world.user_a_id,
            venue_id=world.venue_a_id,
            start_at=started_at.replace(tzinfo=None),
            end_at=(started_at + timedelta(hours=1)).replace(tzinfo=None),
            people_count=2,
            purpose="已开始预约",
            status="PENDING",
        )
        session.add(started)
        session.commit()
        started_id = started.id
    assert client.post(
        f"/api/v1/admin/reservations/{started_id}/approve",
        headers=world.headers(world.admin_id),
    ).status_code == 409

    day = _future_day(15)
    reservation_id = _seed_reservation(
        world,
        user_id=world.user_a_id,
        venue_id=world.venue_b_id,
        day=day,
        start_hour=9,
        end_hour=10,
        status="PENDING",
    )
    with SessionLocal() as session:
        venue = session.get(Venue, world.venue_b_id)
        venue.status = VenueStatus.MAINTENANCE.value
        session.commit()
    assert client.post(
        f"/api/v1/admin/reservations/{reservation_id}/approve",
        headers=world.headers(world.admin_id),
    ).status_code == 409
    with SessionLocal() as session:
        venue = session.get(Venue, world.venue_b_id)
        venue.status = VenueStatus.OPEN.value
        session.commit()
    assert client.post(
        f"/api/v1/admin/reservations/{reservation_id}/approve",
        headers=world.headers(world.admin_id),
    ).status_code == 200


def test_review_updates_only_target_and_preserves_other_pending_rows(
    client: TestClient,
    world: ReservationWorld,
) -> None:
    day = _future_day(16)
    target_id = _seed_reservation(
        world,
        user_id=world.user_a_id,
        venue_id=world.venue_a_id,
        day=day,
        start_hour=9,
        end_hour=10,
        status="PENDING",
    )
    other_id = _seed_reservation(
        world,
        user_id=world.user_b_id,
        venue_id=world.venue_a_id,
        day=day,
        start_hour=11,
        end_hour=12,
        status="PENDING",
    )
    response = client.post(
        f"/api/v1/admin/reservations/{target_id}/approve",
        json={"review_comment": "仅批准目标预约"},
        headers=world.headers(world.admin_id),
    )
    assert response.status_code == 200
    with SessionLocal() as session:
        other = session.get(Reservation, other_id)
        assert other.status == "PENDING"
        assert other.reviewed_by is None
        assert other.reviewed_at is None
        assert other.review_comment is None


def test_two_admin_requests_competing_for_same_pending_reservation(
    world: ReservationWorld,
) -> None:
    day = _future_day(17)
    reservation_id = _seed_reservation(
        world,
        user_id=world.user_a_id,
        venue_id=world.venue_a_id,
        day=day,
        start_hour=9,
        end_hour=10,
        status="PENDING",
    )
    barrier = threading.Barrier(2)
    requests = [
        ("approve", world.admin_id, {"review_comment": "管理员 A 批准"}),
        ("reject", world.second_admin_id, {"review_comment": "管理员 B 拒绝"}),
    ]

    def review(request):
        action, admin_id, payload = request
        with TestClient(app, raise_server_exceptions=False) as thread_client:
            barrier.wait(timeout=5)
            response = thread_client.post(
                f"/api/v1/admin/reservations/{reservation_id}/{action}",
                json=payload,
                headers=world.headers(admin_id),
            )
            return action, admin_id, response.status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(review, requests))

    assert sorted(result[2] for result in results) == [200, 409]
    winner = next(result for result in results if result[2] == 200)
    expected_status = "APPROVED" if winner[0] == "approve" else "REJECTED"
    expected_comment = (
        "管理员 A 批准" if winner[0] == "approve" else "管理员 B 拒绝"
    )
    with SessionLocal() as session:
        stored = session.get(Reservation, reservation_id)
        assert stored.status == expected_status
        assert stored.reviewed_by == winner[1]
        assert stored.reviewed_at is not None
        assert stored.review_comment == expected_comment


def test_admin_approval_and_user_cancel_serialize_without_invalid_state(
    world: ReservationWorld,
) -> None:
    day = _future_day(18)
    reservation_id = _seed_reservation(
        world,
        user_id=world.user_a_id,
        venue_id=world.venue_a_id,
        day=day,
        start_hour=9,
        end_hour=10,
        status="PENDING",
    )
    barrier = threading.Barrier(2)

    def approve() -> int:
        with TestClient(app, raise_server_exceptions=False) as thread_client:
            barrier.wait(timeout=5)
            return thread_client.post(
                f"/api/v1/admin/reservations/{reservation_id}/approve",
                json={"review_comment": "与取消并发"},
                headers=world.headers(world.admin_id),
            ).status_code

    def cancel() -> int:
        with TestClient(app, raise_server_exceptions=False) as thread_client:
            barrier.wait(timeout=5)
            return thread_client.post(
                f"/api/v1/reservations/{reservation_id}/cancel",
                json={"cancel_reason": "用户并发取消"},
                headers=world.headers(world.user_a_id),
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        approve_future = executor.submit(approve)
        cancel_future = executor.submit(cancel)
        approve_status = approve_future.result(timeout=10)
        cancel_status = cancel_future.result(timeout=10)

    assert cancel_status == 200
    assert approve_status in {200, 409}
    with SessionLocal() as session:
        stored = session.get(Reservation, reservation_id)
        assert stored.status == "CANCELLED"
        if approve_status == 200:
            assert stored.reviewed_by == world.admin_id
            assert stored.reviewed_at is not None
        else:
            assert stored.reviewed_by is None
            assert stored.reviewed_at is None
        assert stored.cancel_reason == "用户并发取消"


def test_admin_reject_and_user_cancel_allow_only_one_decision(
    world: ReservationWorld,
) -> None:
    day = _future_day(19)
    reservation_id = _seed_reservation(
        world,
        user_id=world.user_a_id,
        venue_id=world.venue_a_id,
        day=day,
        start_hour=9,
        end_hour=10,
        status="PENDING",
    )
    barrier = threading.Barrier(2)

    def reject() -> int:
        with TestClient(app, raise_server_exceptions=False) as thread_client:
            barrier.wait(timeout=5)
            return thread_client.post(
                f"/api/v1/admin/reservations/{reservation_id}/reject",
                json={"review_comment": "管理员并发拒绝"},
                headers=world.headers(world.admin_id),
            ).status_code

    def cancel() -> int:
        with TestClient(app, raise_server_exceptions=False) as thread_client:
            barrier.wait(timeout=5)
            return thread_client.post(
                f"/api/v1/reservations/{reservation_id}/cancel",
                headers=world.headers(world.user_a_id),
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        reject_future = executor.submit(reject)
        cancel_future = executor.submit(cancel)
        reject_status = reject_future.result(timeout=10)
        cancel_status = cancel_future.result(timeout=10)

    assert sorted([reject_status, cancel_status]) == [200, 409]
    with SessionLocal() as session:
        stored = session.get(Reservation, reservation_id)
        if reject_status == 200:
            assert stored.status == "REJECTED"
            assert stored.reviewed_by == world.admin_id
            assert stored.review_comment == "管理员并发拒绝"
            assert stored.cancel_reason is None
        else:
            assert stored.status == "CANCELLED"
            assert stored.reviewed_by is None
            assert stored.reviewed_at is None


