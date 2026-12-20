from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from app.core.password import get_password_hash
from app.core.tokens import create_access_token
from app.db.session import engine, get_db
from app.main import app
from app.models import Facility, Role, User, Venue, VenueCategory, VenueFacility
from app.services.demo_data_service import DEMO_VENUES, initialize_demo_data

pytestmark = pytest.mark.mysql

CATEGORY_URL = "/api/v1/admin/categories"
FACILITY_URL = "/api/v1/admin/facilities"
VENUE_URL = "/api/v1/admin/venues"
PUBLIC_URL = "/api/v1"
TEST_PASSWORD = "Resource-Test-Password-2026!"


@pytest.fixture(scope="module")
def password_hash() -> str:
    return get_password_hash(TEST_PASSWORD)


@pytest.fixture
def accounts(
    db_session: Session,
    password_hash: str,
) -> dict[str, User]:
    roles = {
        role.code: role
        for role in db_session.scalars(
            select(Role).where(Role.code.in_(("USER", "ADMIN")))
        )
    }
    for code, name in (("USER", "普通用户"), ("ADMIN", "管理员")):
        if code not in roles:
            roles[code] = Role(code=code, name=name)
            db_session.add(roles[code])
    db_session.flush()

    admin = User(
        username="resource_api_admin",
        password_hash=password_hash,
        role=roles["ADMIN"],
        status="ACTIVE",
    )
    ordinary = User(
        username="resource_api_user",
        password_hash=password_hash,
        role=roles["USER"],
        status="ACTIVE",
    )
    db_session.add_all([admin, ordinary])
    db_session.flush()
    return {"admin": admin, "user": ordinary}


@pytest.fixture
def client(db_session: Session, accounts: dict[str, User]) -> Iterator[TestClient]:
    del accounts
    previous_overrides = dict(app.dependency_overrides)
    app.dependency_overrides[get_db] = lambda: db_session
    try:
        with TestClient(app, raise_server_exceptions=False) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)


def _headers(account: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(account.id)}"}


def _create_category(
    client: TestClient,
    admin: User,
    name: str = "测试分类",
    **overrides,
) -> dict:
    payload = {
        "name": name,
        "description": "资源接口测试分类",
        "sort_order": 10,
        "status": "ACTIVE",
        **overrides,
    }
    response = client.post(CATEGORY_URL, json=payload, headers=_headers(admin))
    assert response.status_code == 201, response.text
    return response.json()


def _create_facility(
    client: TestClient,
    admin: User,
    name: str = "测试设施",
) -> dict:
    response = client.post(
        FACILITY_URL,
        json={"name": name, "description": "资源接口测试设施"},
        headers=_headers(admin),
    )
    assert response.status_code == 201, response.text
    return response.json()


def _venue_payload(
    category_id: int,
    *,
    name: str = "测试场地",
    location: str = "测试楼一层",
    facility_ids: list[int] | None = None,
    status: str = "OPEN",
    capacity: int = 40,
) -> dict:
    return {
        "category_id": category_id,
        "name": name,
        "location": location,
        "capacity": capacity,
        "description": "用于集成测试的场地",
        "image_url": None,
        "status": status,
        "open_time": "08:00:00",
        "close_time": "22:00:00",
        "facility_ids": facility_ids or [],
    }


def _create_venue(
    client: TestClient,
    admin: User,
    category_id: int,
    **overrides,
) -> dict:
    response = client.post(
        VENUE_URL,
        json=_venue_payload(category_id, **overrides),
        headers=_headers(admin),
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_resource_tables_constraints_and_indexes_exist() -> None:
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())

    assert {
        "facilities",
        "venue_categories",
        "venues",
        "venue_facilities",
    }.issubset(tables)
    venue_facility_pk = inspector.get_pk_constraint("venue_facilities")
    assert venue_facility_pk["constrained_columns"] == ["venue_id", "facility_id"]
    assert {
        foreign_key["referred_table"]
        for foreign_key in inspector.get_foreign_keys("venue_facilities")
    } == {"venues", "facilities"}
    assert any(
        index["name"] == "ix_venues_status_category"
        for index in inspector.get_indexes("venues")
    )


def test_category_crud_duplicate_and_unused_delete(
    client: TestClient,
    accounts: dict[str, User],
) -> None:
    admin = accounts["admin"]
    category = _create_category(client, admin, "教室")

    duplicate = client.post(
        CATEGORY_URL,
        json={"name": "教室"},
        headers=_headers(admin),
    )
    assert duplicate.status_code == 409

    updated = client.patch(
        f"{CATEGORY_URL}/{category['id']}",
        json={"description": "更新后的分类说明", "sort_order": 25},
        headers=_headers(admin),
    )
    assert updated.status_code == 200
    assert updated.json()["sort_order"] == 25

    public_list = client.get(f"{PUBLIC_URL}/categories")
    assert category["id"] in {item["id"] for item in public_list.json()}

    deleted = client.delete(
        f"{CATEGORY_URL}/{category['id']}",
        headers=_headers(admin),
    )
    assert deleted.status_code == 204
    assert client.get(f"{CATEGORY_URL}/{category['id']}", headers=_headers(admin)).status_code == 404


def test_facility_crud_duplicate_usage_and_association_removal(
    client: TestClient,
    accounts: dict[str, User],
) -> None:
    admin = accounts["admin"]
    category = _create_category(client, admin, "多媒体空间")
    facility = _create_facility(client, admin, "投影仪")

    duplicate = client.post(
        FACILITY_URL,
        json={"name": "投影仪"},
        headers=_headers(admin),
    )
    assert duplicate.status_code == 409

    updated = client.patch(
        f"{FACILITY_URL}/{facility['id']}",
        json={"description": "高清投影设备"},
        headers=_headers(admin),
    )
    assert updated.status_code == 200
    assert updated.json()["description"] == "高清投影设备"

    venue = _create_venue(
        client,
        admin,
        category["id"],
        name="投影教室",
        facility_ids=[facility["id"]],
    )
    assert [item["id"] for item in venue["facilities"]] == [facility["id"]]

    usage = client.get(
        f"{FACILITY_URL}/{facility['id']}",
        headers=_headers(admin),
    )
    assert usage.status_code == 200
    assert usage.json()["venue_count"] == 1
    assert usage.json()["used_by_venues"][0]["id"] == venue["id"]
    assert client.delete(
        f"{FACILITY_URL}/{facility['id']}",
        headers=_headers(admin),
    ).status_code == 409

    removed = client.put(
        f"{VENUE_URL}/{venue['id']}/facilities",
        json={"facility_ids": []},
        headers=_headers(admin),
    )
    assert removed.status_code == 200
    assert removed.json()["facilities"] == []

    detail = client.get(f"{FACILITY_URL}/{facility['id']}", headers=_headers(admin))
    assert detail.status_code == 200
    assert detail.json()["venue_count"] == 0
    assert client.delete(
        f"{FACILITY_URL}/{facility['id']}",
        headers=_headers(admin),
    ).status_code == 204


def test_venue_create_update_detail_and_invalid_relations(
    client: TestClient,
    accounts: dict[str, User],
) -> None:
    admin = accounts["admin"]
    category = _create_category(client, admin, "会议室类别")
    facility_one = _create_facility(client, admin, "白板")
    facility_two = _create_facility(client, admin, "空调")
    venue = _create_venue(
        client,
        admin,
        category["id"],
        name="第一会议室",
        location="行政楼 201",
        facility_ids=[facility_one["id"], facility_two["id"]],
    )

    updated = client.patch(
        f"{VENUE_URL}/{venue['id']}",
        json={
            "name": "第一会议室（更新）",
            "capacity": 80,
            "description": "更新后的场地描述",
            "status": "MAINTENANCE",
            "facility_ids": [facility_two["id"]],
        },
        headers=_headers(admin),
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "第一会议室（更新）"
    assert updated.json()["status"] == "MAINTENANCE"
    assert [item["id"] for item in updated.json()["facilities"]] == [facility_two["id"]]

    invalid_capacity = client.post(
        VENUE_URL,
        json=_venue_payload(category["id"], capacity=0),
        headers=_headers(admin),
    )
    assert invalid_capacity.status_code == 400

    bad_category = client.post(
        VENUE_URL,
        json=_venue_payload(2_147_483_647),
        headers=_headers(admin),
    )
    assert bad_category.status_code == 404

    bad_facility = client.post(
        VENUE_URL,
        json=_venue_payload(
            category["id"],
            facility_ids=[2_147_483_647],
        ),
        headers=_headers(admin),
    )
    assert bad_facility.status_code == 404


def test_search_filter_pagination_status_visibility_and_sort_whitelist(
    client: TestClient,
    accounts: dict[str, User],
) -> None:
    admin = accounts["admin"]
    category = _create_category(client, admin, "体育场馆")
    facility = _create_facility(client, admin, "篮球架")
    first = _create_venue(
        client,
        admin,
        category["id"],
        name="东区篮球场",
        location="东区运动场",
        facility_ids=[facility["id"]],
        capacity=40,
    )
    second = _create_venue(
        client,
        admin,
        category["id"],
        name="西区篮球场",
        location="西区运动场",
        facility_ids=[],
        capacity=60,
    )
    _create_venue(
        client,
        admin,
        category["id"],
        name="维护中的球馆",
        location="综合馆",
        status="MAINTENANCE",
    )

    keyword_result = client.get(f"{PUBLIC_URL}/venues", params={"keyword": "东区"})
    assert [item["id"] for item in keyword_result.json()["items"]] == [first["id"]]

    facility_result = client.get(
        f"{PUBLIC_URL}/venues",
        params={"facility_id": facility["id"]},
    )
    assert [item["id"] for item in facility_result.json()["items"]] == [first["id"]]

    page_one = client.get(
        f"{PUBLIC_URL}/venues",
        params={"page": 1, "page_size": 1, "sort_by": "capacity_desc"},
    )
    page_two = client.get(
        f"{PUBLIC_URL}/venues",
        params={"page": 2, "page_size": 1, "sort_by": "capacity_desc"},
    )
    assert page_one.json()["total"] == 2
    assert page_one.json()["total_pages"] == 2
    assert page_one.json()["items"][0]["id"] == second["id"]
    assert page_two.json()["items"][0]["id"] == first["id"]

    admin_maintenance = client.get(
        VENUE_URL,
        params={"status": "MAINTENANCE"},
        headers=_headers(admin),
    )
    assert admin_maintenance.status_code == 200
    assert admin_maintenance.json()["total"] == 1

    invalid_sort = client.get(
        f"{PUBLIC_URL}/venues",
        params={"sort_by": "id; DROP TABLE venues"},
    )
    assert invalid_sort.status_code == 400


def test_public_visibility_respects_venue_and_category_status(
    client: TestClient,
    accounts: dict[str, User],
) -> None:
    admin = accounts["admin"]
    category = _create_category(client, admin, "实验室类别")
    facility = _create_facility(client, admin, "实验设备")
    venue = _create_venue(
        client,
        admin,
        category["id"],
        name="公开实验室",
        facility_ids=[facility["id"]],
    )
    assert client.get(f"{PUBLIC_URL}/venues/{venue['id']}").status_code == 200
    assert facility["id"] in {
        item["id"] for item in client.get(f"{PUBLIC_URL}/facilities").json()
    }

    client.patch(
        f"{VENUE_URL}/{venue['id']}",
        json={"status": "MAINTENANCE"},
        headers=_headers(admin),
    )
    assert client.get(f"{PUBLIC_URL}/venues/{venue['id']}").status_code == 404

    client.patch(
        f"{VENUE_URL}/{venue['id']}",
        json={"status": "OPEN"},
        headers=_headers(admin),
    )
    client.patch(
        f"{CATEGORY_URL}/{category['id']}",
        json={"status": "DISABLED"},
        headers=_headers(admin),
    )
    assert client.get(f"{PUBLIC_URL}/venues/{venue['id']}").status_code == 404
    assert category["id"] not in {
        item["id"] for item in client.get(f"{PUBLIC_URL}/categories").json()
    }


def test_referenced_category_cannot_be_deleted_and_venue_delete_is_logical(
    client: TestClient,
    accounts: dict[str, User],
) -> None:
    admin = accounts["admin"]
    category = _create_category(client, admin, "活动空间类别")
    facility = _create_facility(client, admin, "音响设备")
    venue = _create_venue(
        client,
        admin,
        category["id"],
        name="多功能厅",
        facility_ids=[facility["id"]],
    )

    category_delete = client.delete(
        f"{CATEGORY_URL}/{category['id']}",
        headers=_headers(admin),
    )
    assert category_delete.status_code == 409

    venue_delete = client.delete(
        f"{VENUE_URL}/{venue['id']}",
        headers=_headers(admin),
    )
    assert venue_delete.status_code == 200
    assert venue_delete.json()["status"] == "DISABLED"
    assert [item["id"] for item in venue_delete.json()["facilities"]] == [facility["id"]]

    detail = client.get(f"{VENUE_URL}/{venue['id']}", headers=_headers(admin))
    assert detail.status_code == 200
    assert detail.json()["status"] == "DISABLED"


def test_admin_permissions_and_body_spoofing_are_enforced(
    client: TestClient,
    accounts: dict[str, User],
    db_session: Session,
) -> None:
    admin = accounts["admin"]
    ordinary = accounts["user"]
    category = _create_category(client, admin, "权限测试分类")

    assert client.post(
        CATEGORY_URL,
        json={"name": "未登录分类"},
    ).status_code == 401
    assert client.post(
        CATEGORY_URL,
        json={"name": "普通用户分类", "role": "ADMIN"},
        headers=_headers(ordinary),
    ).status_code == 403
    spoofed_venue = _venue_payload(category["id"])
    spoofed_venue.update({"is_admin": True, "role": "ADMIN"})
    assert client.post(
        f"{VENUE_URL}?role=ADMIN&is_admin=true",
        json=spoofed_venue,
        headers=_headers(ordinary),
    ).status_code == 403
    assert client.get(VENUE_URL, headers=_headers(ordinary)).status_code == 403
    assert db_session.scalar(select(Facility).where(Facility.name == "未创建")) is None


def test_demo_data_initialization_is_idempotent(
    db_session: Session,
) -> None:
    first = initialize_demo_data(db_session)
    second = initialize_demo_data(db_session)

    assert first["venues_created"] == len(DEMO_VENUES)
    assert first["links_created"] > 0
    assert second["venues_created"] == 0
    assert second["links_created"] == 0
    assert db_session.scalar(
        select(VenueCategory).where(VenueCategory.name == "教室")
    ) is not None
    assert db_session.scalar(
        select(VenueFacility).join(Venue).where(Venue.name == "演示：东区篮球场")
    ) is not None

