from datetime import time

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.models import Facility, Venue, VenueCategory, VenueFacility, VenueStatus
from app.models.venue_category import CategoryStatus

DEMO_CATEGORIES = (
    ("教室", "用于课程、研讨与小型培训的普通教室", 10),
    ("会议室", "适合会议、答辩和团队讨论的空间", 20),
    ("体育场地", "面向日常锻炼与体育活动的室内外场地", 30),
)

DEMO_FACILITIES = (
    ("投影仪", "用于画面投影与演示"),
    ("白板", "可书写的教学白板"),
    ("空调", "可调节室内温度"),
    ("网络", "提供校园网络接入"),
    ("音响", "用于语音扩声与活动播放"),
    ("篮球架", "篮球场地配套设备"),
)

DEMO_VENUES = (
    {
        "name": "演示：明德智慧教室",
        "category": "教室",
        "location": "明德楼一层 101",
        "capacity": 60,
        "description": "配备投影、白板和网络的示例教室。",
        "open_time": time(8, 0),
        "close_time": time(22, 0),
        "facilities": ("投影仪", "白板", "空调", "网络"),
    },
    {
        "name": "演示：行政楼第一会议室",
        "category": "会议室",
        "location": "行政楼二层 205",
        "capacity": 30,
        "description": "适合小型会议与答辩活动的示例会议室。",
        "open_time": time(8, 0),
        "close_time": time(21, 0),
        "facilities": ("投影仪", "白板", "空调"),
    },
    {
        "name": "演示：东区篮球场",
        "category": "体育场地",
        "location": "东区运动场",
        "capacity": 40,
        "description": "适合篮球活动的示例体育场地。",
        "open_time": time(6, 0),
        "close_time": time(22, 0),
        "facilities": ("篮球架", "音响"),
    },
)


def _get_or_create_named(session: Session, model, name: str, defaults: dict):
    item = session.scalar(select(model).where(model.name == name))
    if item is None:
        item = model(name=name, **defaults)
        session.add(item)
        session.flush()
    return item


def initialize_demo_data(session: Session) -> dict[str, int]:
    categories = {
        name: _get_or_create_named(
            session,
            VenueCategory,
            name,
            {
                "description": description,
                "sort_order": sort_order,
                "status": CategoryStatus.ACTIVE.value,
            },
        )
        for name, description, sort_order in DEMO_CATEGORIES
    }
    facilities = {
        name: _get_or_create_named(
            session,
            Facility,
            name,
            {"description": description},
        )
        for name, description in DEMO_FACILITIES
    }

    created_venues = 0
    created_links = 0
    for definition in DEMO_VENUES:
        venue = session.scalar(
            select(Venue).where(
                Venue.name == definition["name"],
                Venue.location == definition["location"],
            )
        )
        if venue is None:
            venue = Venue(
                category=categories[definition["category"]],
                name=definition["name"],
                location=definition["location"],
                capacity=definition["capacity"],
                description=definition["description"],
                status=VenueStatus.OPEN.value,
                open_time=definition["open_time"],
                close_time=definition["close_time"],
            )
            session.add(venue)
            session.flush()
            created_venues += 1

        existing_facility_ids = set(
            session.scalars(
                select(VenueFacility.facility_id).where(
                    VenueFacility.venue_id == venue.id
                )
            )
        )
        for facility_name in definition["facilities"]:
            facility = facilities[facility_name]
            if facility.id not in existing_facility_ids:
                session.add(VenueFacility(venue=venue, facility=facility))
                existing_facility_ids.add(facility.id)
                created_links += 1

    session.flush()
    return {
        "categories": len(DEMO_CATEGORIES),
        "facilities": len(DEMO_FACILITIES),
        "venues_created": created_venues,
        "links_created": created_links,
    }


def cleanup_demo_data(session: Session) -> dict[str, int]:
    demo_filters = [
        (Venue.name == definition["name"]) & (Venue.location == definition["location"])
        for definition in DEMO_VENUES
    ]
    demo_venue_ids = list(session.scalars(select(Venue.id).where(or_(*demo_filters))))
    removed_venues = len(demo_venue_ids)
    if demo_venue_ids:
        session.execute(
            delete(VenueFacility).where(VenueFacility.venue_id.in_(demo_venue_ids))
        )
        session.execute(delete(Venue).where(Venue.id.in_(demo_venue_ids)))

    category_names = [item[0] for item in DEMO_CATEGORIES]
    referenced_categories = select(Venue.id).where(Venue.category_id == VenueCategory.id)
    removed_categories = session.execute(
        delete(VenueCategory).where(
            VenueCategory.name.in_(category_names),
            ~referenced_categories.exists(),
        )
    ).rowcount

    facility_names = [item[0] for item in DEMO_FACILITIES]
    referenced_facilities = select(VenueFacility.venue_id).where(
        VenueFacility.facility_id == Facility.id
    )
    removed_facilities = session.execute(
        delete(Facility).where(
            Facility.name.in_(facility_names),
            ~referenced_facilities.exists(),
        )
    ).rowcount
    session.commit()
    return {
        "venues": removed_venues,
        "categories": removed_categories or 0,
        "facilities": removed_facilities or 0,
    }

