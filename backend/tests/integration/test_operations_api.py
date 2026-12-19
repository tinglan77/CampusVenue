from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, time, timedelta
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
    Notice,
    Reservation,
    Review,
    Role,
    User,
    Venue,
    VenueCategory,
)
from app.models.venue import VenueStatus
from app.models.venue_category import CategoryStatus

pytestmark = pytest.mark.mysql

TEST_PASSWORD = "Operations-Test-Password-2026!"


@dataclass(frozen=True)
class OperationsWorld:
    suffix: str
    admin_id: int
    second_admin_id: int
    user_a_id: int
    user_b_id: int
    category_one_id: int
    category_two_id: int
    venue_one_id: int
    venue_two_id: int
    disabled_venue_id: int

    @staticmethod
    def headers(user_id: int) -> dict[str, str]:
        return {"Authorization": f"Bearer {create_access_token(user_id)}"}


@pytest.fixture(scope="module")
def password_hash() -> str:
    return get_password_hash(TEST_PASSWORD)


@pytest.fixture
def world(password_hash: str):
    suffix = uuid4().hex[:8]
    user_ids: list[int] = []
    venue_ids: list[int] = []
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

        def add_user(label: str, role: Role) -> User:
            user = User(
                username=f"{label}-{suffix}",
                password_hash=password_hash,
                real_name=f"{label}姓名",
                student_no=f"NO-{suffix}-{label[-1]}",
                email=f"{label}@example.edu.cn",
                phone="13800000000",
                role=role,
                status="ACTIVE",
            )
            session.add(user)
            session.flush()
            user_ids.append(user.id)
            return user

        admin = add_user("ops_admin1", roles["ADMIN"])
        second_admin = add_user("ops_admin2", roles["ADMIN"])
        user_a = add_user("ops_usera", roles["USER"])
        user_b = add_user("ops_userb", roles["USER"])

        category_one = VenueCategory(
            name=f"运营分类一-{suffix}",
            status=CategoryStatus.ACTIVE.value,
            sort_order=1,
        )
        category_two = VenueCategory(
            name=f"运营分类二-{suffix}",
            status=CategoryStatus.ACTIVE.value,
            sort_order=2,
        )
        session.add_all([category_one, category_two])
        session.flush()
        category_ids.extend([category_one.id, category_two.id])

        def add_venue(name: str, category: VenueCategory, status: str) -> Venue:
            venue = Venue(
                category=category,
                name=f"{name}-{suffix}",
                location=f"运营楼-{suffix}",
                capacity=30,
                status=status,
                open_time=time(8, 0),
                close_time=time(22, 0),
            )
            session.add(venue)
            session.flush()
            venue_ids.append(venue.id)
            return venue

        venue_one = add_venue("运营场地一", category_one, VenueStatus.OPEN.value)
        venue_two = add_venue("运营场地二", category_one, VenueStatus.MAINTENANCE.value)
        disabled_venue = add_venue("停用场地", category_two, VenueStatus.DISABLED.value)
        session.commit()
        data = OperationsWorld(
            suffix=suffix,
            admin_id=admin.id,
            second_admin_id=second_admin.id,
            user_a_id=user_a.id,
            user_b_id=user_b.id,
            category_one_id=category_one.id,
            category_two_id=category_two.id,
            venue_one_id=venue_one.id,
            venue_two_id=venue_two.id,
            disabled_venue_id=disabled_venue.id,
        )
    try:
        yield data
    finally:
        with SessionLocal() as session:
            reservation_ids = list(
                session.scalars(
                    select(Reservation.id).where(
                        (Reservation.user_id.in_(user_ids))
                        | (Reservation.venue_id.in_(venue_ids))
                    )
                )
            )
            if reservation_ids:
                session.execute(
                    delete(Review).where(Review.reservation_id.in_(reservation_ids))
                )
                session.execute(
                    delete(Reservation).where(Reservation.id.in_(reservation_ids))
                )
            session.execute(delete(Notice).where(Notice.created_by.in_(user_ids)))
            session.execute(delete(Venue).where(Venue.id.in_(venue_ids)))
            session.execute(
                delete(VenueCategory).where(VenueCategory.id.in_(category_ids))
            )
            session.execute(delete(User).where(User.id.in_(user_ids)))
            session.commit()


@pytest.fixture
def client() -> TestClient:
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


def _at(day, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute)).replace(
        tzinfo=CAMPUS_TIMEZONE
    )


def _seed_reservation(
    world: OperationsWorld,
    *,
    user_id: int | None = None,
    venue_id: int | None = None,
    status: str = "PENDING",
    start_at: datetime | None = None,
    end_at: datetime | None = None,
    purpose: str = "运营测试预约",
    reviewed_by: int | None = None,
    reviewed_at: datetime | None = None,
    review_comment: str | None = None,
) -> int:
    now = campus_now().replace(microsecond=0)
    start = start_at or (now + timedelta(days=2))
    end = end_at or (start + timedelta(hours=1))
    with SessionLocal() as session:
        reservation = Reservation(
            user_id=user_id or world.user_a_id,
            venue_id=venue_id or world.venue_one_id,
            start_at=start.replace(tzinfo=None),
            end_at=end.replace(tzinfo=None),
            people_count=5,
            purpose=purpose,
            status=status,
            reviewed_by=reviewed_by,
            reviewed_at=reviewed_at.replace(tzinfo=None) if reviewed_at else None,
            review_comment=review_comment,
        )
        session.add(reservation)
        session.commit()
        return reservation.id


def test_user_management_list_detail_privacy_and_permissions(
    client: TestClient,
    world: OperationsWorld,
) -> None:
    _seed_reservation(world, user_id=world.user_a_id, status="PENDING")
    _seed_reservation(
        world,
        user_id=world.user_a_id,
        status="APPROVED",
        reviewed_by=world.admin_id,
        reviewed_at=campus_now(),
    )
    headers = world.headers(world.admin_id)
    url = "/api/v1/admin/users"

    assert client.get(url).status_code == 401
    assert client.get(
        url,
        headers=world.headers(world.user_a_id),
    ).status_code == 403

    response = client.get(
        url,
        params={"keyword": f"ops_usera-{world.suffix}", "role_code": "USER"},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["total"] == 1
    item = response.json()["items"][0]
    assert item["username"] == f"ops_usera-{world.suffix}"
    assert item["role"]["code"] == "USER"
    assert "password_hash" not in response.text
    assert '"email"' not in response.text
    assert '"phone"' not in response.text

    detail = client.get(f"{url}/{world.user_a_id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["email"].endswith("@example.edu.cn")
    assert detail.json()["reservation_stats"] == {
        "total": 2,
        "pending": 1,
        "approved": 1,
        "rejected": 0,
        "cancelled": 0,
        "completed": 0,
    }
    assert client.get(f"{url}/2147483647", headers=headers).status_code == 404
    assert client.get(
        url,
        params={"sort_by": "password_hash; DROP TABLE users"},
        headers=headers,
    ).status_code == 400


def test_user_status_and_role_changes_invalidate_tokens_and_protect_admin(
    client: TestClient,
    world: OperationsWorld,
) -> None:
    admin_headers = world.headers(world.admin_id)
    user_headers = world.headers(world.user_a_id)
    status_url = f"/api/v1/admin/users/{world.user_a_id}/status"
    role_url = f"/api/v1/admin/users/{world.user_a_id}/role"

    disabled = client.patch(
        status_url,
        json={"status": "DISABLED"},
        headers=admin_headers,
    )
    assert disabled.status_code == 200
    assert disabled.json()["status"] == "DISABLED"
    assert client.get("/api/v1/auth/me", headers=user_headers).status_code == 401
    assert client.post(
        "/api/v1/auth/login",
        data={
            "username": f"ops_usera-{world.suffix}",
            "password": TEST_PASSWORD,
        },
    ).status_code == 401

    enabled = client.patch(
        status_url,
        json={"status": "ACTIVE"},
        headers=admin_headers,
    )
    assert enabled.status_code == 200
    assert client.post(
        "/api/v1/auth/login",
        data={
            "username": f"ops_usera-{world.suffix}",
            "password": TEST_PASSWORD,
        },
    ).status_code == 200
    assert client.patch(
        role_url,
        json={"role_code": "ADMIN"},
        headers=world.headers(world.user_a_id),
    ).status_code == 403

    promoted = client.patch(
        role_url,
        json={"role_code": "ADMIN"},
        headers=admin_headers,
    )
    assert promoted.status_code == 200
    assert promoted.json()["role"]["code"] == "ADMIN"
    assert client.get(
        "/api/v1/auth/me",
        headers=world.headers(world.user_a_id),
    ).json()["role"]["code"] == "ADMIN"
    assert client.patch(
        role_url,
        json={"role_code": "SUPER_ADMIN"},
        headers=admin_headers,
    ).status_code == 400
    assert client.patch(
        role_url,
        json={"role_code": "USER"},
        headers=world.headers(world.user_a_id),
    ).status_code == 409

    assert client.patch(
        f"/api/v1/admin/users/{world.admin_id}/status",
        json={"status": "DISABLED"},
        headers=admin_headers,
    ).status_code == 409
    assert client.patch(
        f"/api/v1/admin/users/{world.admin_id}/role",
        json={"role_code": "USER"},
        headers=admin_headers,
    ).status_code == 409
    assert client.delete(
        f"/api/v1/admin/users/{world.user_a_id}",
        headers=admin_headers,
    ).status_code == 405


def test_two_admins_cannot_demote_each_other_simultaneously_into_zero_admins(
    world: OperationsWorld,
) -> None:
    barrier = threading.Barrier(2)
    requests = [
        (world.admin_id, world.second_admin_id),
        (world.second_admin_id, world.admin_id),
    ]

    def demote(pair):
        actor_id, target_id = pair
        with TestClient(app, raise_server_exceptions=False) as thread_client:
            barrier.wait(timeout=5)
            return thread_client.patch(
                f"/api/v1/admin/users/{target_id}/role",
                json={"role_code": "USER"},
                headers=world.headers(actor_id),
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        statuses = list(executor.map(demote, requests))

    assert 200 in statuses
    assert all(status_code in {200, 403, 409} for status_code in statuses)
    with SessionLocal() as session:
        active_admins = session.scalar(
            select(func.count())
            .select_from(User)
            .join(Role, Role.id == User.role_id)
            .where(Role.code == "ADMIN", User.status == "ACTIVE")
        )
    assert active_admins is not None and active_admins >= 1


def test_notice_lifecycle_public_visibility_and_content_validation(
    client: TestClient,
    world: OperationsWorld,
) -> None:
    admin_headers = world.headers(world.admin_id)
    user_headers = world.headers(world.user_a_id)
    admin_url = "/api/v1/admin/notices"
    title = f"运营公告-{world.suffix}"
    content = "第一段纯文本\n\n第二段 <script>alert('x')</script>"

    assert client.get(admin_url).status_code == 401
    assert client.get(admin_url, headers=user_headers).status_code == 403
    assert client.post(
        admin_url,
        json={"title": "  ", "content": ""},
        headers=admin_headers,
    ).status_code == 400

    created = client.post(
        admin_url,
        json={"title": title, "content": content},
        headers=admin_headers,
    )
    assert created.status_code == 201
    notice_id = created.json()["id"]
    assert created.json()["status"] == "DRAFT"
    assert created.json()["creator"]["id"] == world.admin_id
    assert created.json()["published_at"] is None
    assert client.get("/api/v1/notices").json()["total"] == 0
    assert client.get(f"/api/v1/notices/{notice_id}").status_code == 404

    updated = client.patch(
        f"{admin_url}/{notice_id}",
        json={"title": title + "（更新）"},
        headers=admin_headers,
    )
    assert updated.status_code == 200
    published = client.post(
        f"{admin_url}/{notice_id}/publish",
        headers=admin_headers,
    )
    assert published.status_code == 200
    assert published.json()["status"] == "PUBLISHED"
    assert published.json()["published_at"].endswith("+08:00")
    assert client.post(
        f"{admin_url}/{notice_id}/publish",
        headers=admin_headers,
    ).status_code == 409

    public_list = client.get(
        "/api/v1/notices",
        params={"keyword": world.suffix, "page": 1, "page_size": 1},
    )
    assert public_list.status_code == 200
    assert public_list.json()["total"] >= 1
    assert public_list.json()["items"][0]["title"] == title + "（更新）"
    public_detail = client.get(f"/api/v1/notices/{notice_id}")
    assert public_detail.status_code == 200
    assert "<script>" in public_detail.json()["content"]
    assert "creator" not in public_detail.json()

    unpublished = client.post(
        f"{admin_url}/{notice_id}/unpublish",
        headers=admin_headers,
    )
    assert unpublished.status_code == 200
    assert unpublished.json()["status"] == "DRAFT"
    assert unpublished.json()["published_at"] is None
    assert client.get(f"/api/v1/notices/{notice_id}").status_code == 404

    client.post(f"{admin_url}/{notice_id}/publish", headers=admin_headers)
    archived = client.post(
        f"{admin_url}/{notice_id}/archive",
        headers=admin_headers,
    )
    assert archived.status_code == 200
    assert archived.json()["status"] == "ARCHIVED"
    assert client.get(f"/api/v1/notices/{notice_id}").status_code == 404
    assert client.post(
        f"{admin_url}/{notice_id}/archive",
        headers=admin_headers,
    ).status_code == 409
    assert client.patch(
        f"{admin_url}/{notice_id}",
        json={"title": "归档后编辑"},
        headers=admin_headers,
    ).status_code == 409
    assert client.delete(
        f"{admin_url}/{notice_id}",
        headers=admin_headers,
    ).status_code == 409

    draft = client.post(
        admin_url,
        json={"title": f"可删除草稿-{world.suffix}", "content": "草稿正文"},
        headers=admin_headers,
    ).json()
    assert client.delete(
        f"{admin_url}/{draft['id']}",
        headers=admin_headers,
    ).status_code == 204


def test_reservation_completion_requires_ended_approved_and_preserves_review(
    client: TestClient,
    world: OperationsWorld,
) -> None:
    now = campus_now().replace(microsecond=0)
    approved_past = _seed_reservation(
        world,
        status="APPROVED",
        start_at=now - timedelta(hours=2),
        end_at=now - timedelta(hours=1),
        reviewed_by=world.admin_id,
        reviewed_at=now - timedelta(hours=3),
        review_comment="原有审核意见",
    )
    headers = world.headers(world.admin_id)
    url = f"/api/v1/admin/reservations/{approved_past}/complete"
    assert client.post(url).status_code == 401
    assert client.post(
        url,
        headers=world.headers(world.user_a_id),
    ).status_code == 403
    completed = client.post(url, headers=headers)
    assert completed.status_code == 200
    assert completed.json()["status"] == "COMPLETED"
    assert completed.json()["reviewer"]["id"] == world.admin_id
    assert completed.json()["reviewed_at"] is not None
    assert completed.json()["review_comment"] == "原有审核意见"
    assert client.post(url, headers=headers).status_code == 409

    future = _seed_reservation(
        world,
        status="APPROVED",
        start_at=now + timedelta(hours=2),
        end_at=now + timedelta(hours=3),
    )
    assert client.post(
        f"/api/v1/admin/reservations/{future}/complete",
        headers=headers,
    ).status_code == 409
    for status in ("PENDING", "REJECTED", "CANCELLED"):
        reservation_id = _seed_reservation(
            world,
            status=status,
            start_at=now - timedelta(hours=2),
            end_at=now - timedelta(hours=1),
        )
        assert client.post(
            f"/api/v1/admin/reservations/{reservation_id}/complete",
            headers=headers,
        ).status_code == 409
    assert client.post(
        "/api/v1/admin/reservations/2147483647/complete",
        headers=headers,
    ).status_code == 404


def test_concurrent_complete_and_user_cancel_produce_one_transition(
    world: OperationsWorld,
) -> None:
    now = campus_now().replace(microsecond=0)
    reservation_id = _seed_reservation(
        world,
        status="APPROVED",
        start_at=now - timedelta(hours=2),
        end_at=now - timedelta(hours=1),
        reviewed_by=world.admin_id,
        reviewed_at=now - timedelta(hours=3),
        review_comment="并发完成测试",
    )
    barrier = threading.Barrier(2)

    def complete() -> int:
        with TestClient(app, raise_server_exceptions=False) as client:
            barrier.wait(timeout=5)
            return client.post(
                f"/api/v1/admin/reservations/{reservation_id}/complete",
                headers=world.headers(world.admin_id),
            ).status_code

    def cancel() -> int:
        with TestClient(app, raise_server_exceptions=False) as client:
            barrier.wait(timeout=5)
            return client.post(
                f"/api/v1/reservations/{reservation_id}/cancel",
                headers=world.headers(world.user_a_id),
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        complete_future = executor.submit(complete)
        cancel_future = executor.submit(cancel)
        statuses = [complete_future.result(timeout=10), cancel_future.result(timeout=10)]
    assert sorted(statuses) == [200, 409]
    with SessionLocal() as session:
        stored = session.get(Reservation, reservation_id)
        assert stored.status in {"COMPLETED", "CANCELLED"}
        assert stored.review_comment == "并发完成测试"


def test_review_create_update_permissions_public_average_and_duplicate(
    client: TestClient,
    world: OperationsWorld,
) -> None:
    now = campus_now().replace(microsecond=0)
    completed_id = _seed_reservation(
        world,
        status="COMPLETED",
        start_at=now - timedelta(days=3),
        end_at=now - timedelta(days=3) + timedelta(hours=1),
        reviewed_by=world.admin_id,
        reviewed_at=now - timedelta(days=4),
    )
    pending_id = _seed_reservation(world, status="PENDING")
    other_completed_id = _seed_reservation(
        world,
        user_id=world.user_b_id,
        status="COMPLETED",
        start_at=now - timedelta(days=3),
        end_at=now - timedelta(days=3) + timedelta(hours=1),
    )
    user_headers = world.headers(world.user_a_id)

    for rating in (0, 6):
        assert client.post(
            f"/api/v1/reservations/{completed_id}/review",
            json={"rating": rating, "content": "非法评分"},
            headers=user_headers,
        ).status_code == 400
    assert client.post(
        f"/api/v1/reservations/{pending_id}/review",
        json={"rating": 5},
        headers=user_headers,
    ).status_code == 409
    assert client.post(
        f"/api/v1/reservations/{other_completed_id}/review",
        json={"rating": 5},
        headers=user_headers,
    ).status_code == 404

    created = client.post(
        f"/api/v1/reservations/{completed_id}/review",
        json={"rating": 5, "content": "   环境很好，设备齐全  "},
        headers=user_headers,
    )
    assert created.status_code == 201
    review_id = created.json()["id"]
    assert created.json()["rating"] == 5
    assert created.json()["content"] == "环境很好，设备齐全"
    assert created.json()["reservation"]["venue"]["name"].startswith("运营场地一-")
    assert "username" not in created.text
    assert client.post(
        f"/api/v1/reservations/{completed_id}/review",
        json={"rating": 4},
        headers=user_headers,
    ).status_code == 409

    updated = client.patch(
        f"/api/v1/reviews/{review_id}",
        json={"rating": 4, "content": "更新后的评价"},
        headers=user_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["rating"] == 4
    assert updated.json()["reservation"]["id"] == completed_id
    assert client.patch(
        f"/api/v1/reviews/{review_id}",
        json={"rating": 3},
        headers=world.headers(world.user_b_id),
    ).status_code == 404

    public = client.get(
        f"/api/v1/venues/{world.venue_one_id}/reviews",
        params={"page": 1, "page_size": 10},
    )
    assert public.status_code == 200
    assert public.json()["average_rating"] == 4.0
    assert public.json()["review_count"] == 1
    assert public.json()["items"]["items"][0]["content"] == "更新后的评价"
    assert "username" not in public.text
    assert "student_no" not in public.text
    assert "phone" not in public.text
    assert "email" not in public.text

    with SessionLocal() as session:
        venue_two = session.get(Venue, world.venue_two_id)
        venue_two.status = VenueStatus.OPEN.value
        session.commit()
    empty = client.get(f"/api/v1/venues/{world.venue_two_id}/reviews")
    assert empty.status_code == 200
    assert empty.json()["average_rating"] is None
    assert empty.json()["review_count"] == 0
    assert client.get("/api/v1/venues/2147483647/reviews").status_code == 404

    mine = client.get("/api/v1/my-reviews", headers=user_headers)
    assert mine.status_code == 200
    assert mine.json()["total"] == 1
    assert client.get(
        "/api/v1/my-reviews",
        headers=world.headers(world.user_b_id),
    ).json()["total"] == 0


def test_statistics_match_real_database_aggregates_and_scope(
    client: TestClient,
    world: OperationsWorld,
) -> None:
    now = campus_now().replace(microsecond=0)
    current_month = now.strftime("%Y-%m")
    pending_id = _seed_reservation(
        world,
        user_id=world.user_a_id,
        venue_id=world.venue_one_id,
        status="PENDING",
        start_at=now + timedelta(days=2),
        end_at=now + timedelta(days=2, hours=1),
    )
    _seed_reservation(
        world,
        user_id=world.user_a_id,
        venue_id=world.venue_one_id,
        status="APPROVED",
        start_at=now + timedelta(days=3),
        end_at=now + timedelta(days=3, hours=1),
        reviewed_by=world.admin_id,
        reviewed_at=now,
    )
    _seed_reservation(
        world,
        user_id=world.user_a_id,
        venue_id=world.venue_one_id,
        status="REJECTED",
        start_at=now + timedelta(days=4),
        end_at=now + timedelta(days=4, hours=1),
        reviewed_by=world.admin_id,
        reviewed_at=now,
    )
    _seed_reservation(
        world,
        user_id=world.user_b_id,
        venue_id=world.venue_two_id,
        status="CANCELLED",
        start_at=now + timedelta(days=5),
        end_at=now + timedelta(days=5, hours=1),
    )
    completed_id = _seed_reservation(
        world,
        user_id=world.user_a_id,
        venue_id=world.venue_one_id,
        status="COMPLETED",
        start_at=now - timedelta(days=2),
        end_at=now - timedelta(days=2) + timedelta(hours=1),
        reviewed_by=world.admin_id,
        reviewed_at=now,
    )
    with SessionLocal() as session:
        session.add(Review(reservation_id=completed_id, rating=5, content="统计评价"))
        session.commit()

    headers = world.headers(world.admin_id)
    overview = client.get("/api/v1/admin/statistics/overview", headers=headers)
    assert overview.status_code == 200
    body = overview.json()
    assert body["users"] == {"total": 4, "active": 4}
    assert body["venues"] == {"total": 3, "open": 1}
    assert body["reservations"] == {
        "total": 5,
        "pending": 1,
        "approved": 1,
        "rejected": 1,
        "cancelled": 1,
        "completed": 1,
    }

    trend = client.get(
        "/api/v1/admin/statistics/reservations",
        params={"months": 6},
        headers=headers,
    )
    assert trend.status_code == 200
    assert len(trend.json()["trend"]) == 6
    assert trend.json()["trend"][-1] == {
        "month": current_month,
        "submitted": 5,
        "approved": 2,
        "rejected": 1,
    }
    assert any(
        point["submitted"] == 0 and point["approved"] == 0 and point["rejected"] == 0
        for point in trend.json()["trend"][:-1]
    )

    venues = client.get("/api/v1/admin/statistics/venues", headers=headers)
    assert venues.status_code == 200
    popular = venues.json()["popular_venues"]
    assert popular[0]["venue_id"] == world.venue_one_id
    assert popular[0]["reservation_count"] == 2
    assert popular[0]["completed_count"] == 1
    assert all(item["venue_id"] != world.venue_two_id for item in popular)
    category_map = {
        item["category_id"]: item for item in venues.json()["categories"]
    }
    assert category_map[world.category_one_id]["venue_count"] == 2
    assert category_map[world.category_one_id]["reservation_count"] == 2
    assert "APPROVED" in venues.json()["usage_definition"]

    personal = client.get(
        "/api/v1/statistics/me",
        headers=world.headers(world.user_a_id),
    )
    assert personal.status_code == 200
    assert personal.json() == {
        "total": 4,
        "pending": 1,
        "approved": 1,
        "rejected": 1,
        "cancelled": 0,
        "completed": 1,
        "reviewed": 1,
    }
    assert client.get(
        "/api/v1/statistics/me",
        headers=world.headers(world.user_b_id),
    ).json()["total"] == 1
    assert client.get("/api/v1/statistics/me").status_code == 401
    assert client.get(
        "/api/v1/admin/statistics/overview",
        headers=world.headers(world.user_a_id),
    ).status_code == 403
    assert pending_id > 0

