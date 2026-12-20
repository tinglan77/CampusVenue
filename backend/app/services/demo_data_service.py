from datetime import time

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.models import Facility, Venue, VenueCategory, VenueFacility, VenueStatus
DEMO_CATEGORIES = (
    ("教室", "用于课程、研讨与小型培训的普通教室", 10, "ACTIVE"),
    ("会议室", "适合会议、答辩和团队讨论的空间", 20, "ACTIVE"),
    ("体育场地", "面向日常锻炼与体育活动的室内外场地", 30, "ACTIVE"),
    ("报告厅", "适合讲座、路演和大型校园活动的空间", 40, "ACTIVE"),
    ("排练室", "用于音乐、舞蹈和社团节目排练", 50, "ACTIVE"),
    ("临时场地", "用于展示停用状态的演示分类", 90, "DISABLED"),
)

DEMO_FACILITIES = (
    ("投影仪", "用于画面投影与演示"),
    ("白板", "可书写的教学白板"),
    ("空调", "可调节室内温度"),
    ("网络", "提供校园网络接入"),
    ("音响", "用于语音扩声与活动播放"),
    ("篮球架", "篮球场地配套设备"),
    ("麦克风", "用于主持、讲座和舞台扩声"),
    ("舞台灯光", "用于报告厅和演出舞台照明"),
    ("饮水机", "提供冷热水与直饮水"),
    ("无障碍通道", "方便轮椅和行动不便人员通行"),
    ("可移动桌椅", "可按活动需求灵活调整座位布局"),
    ("钢琴", "用于合唱与节目排练"),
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
    {
        "name": "演示：博学楼多媒体教室",
        "category": "教室",
        "location": "博学楼三层 301",
        "capacity": 90,
        "description": "面向大班课程、公开课与学术社团活动的多媒体教室。",
        "open_time": time(8, 0),
        "close_time": time(22, 0),
        "status": "OPEN",
        "facilities": ("投影仪", "白板", "空调", "网络", "音响", "麦克风"),
    },
    {
        "name": "演示：图书馆小组研讨室",
        "category": "会议室",
        "location": "图书馆四层 402",
        "capacity": 12,
        "description": "适合小组讨论、课程项目和论文答辩预演的安静空间。",
        "open_time": time(8, 30),
        "close_time": time(21, 30),
        "status": "OPEN",
        "facilities": ("投影仪", "白板", "空调", "网络", "可移动桌椅"),
    },
    {
        "name": "演示：西区羽毛球馆",
        "category": "体育场地",
        "location": "西区综合体育馆一层",
        "capacity": 24,
        "description": "拥有四片标准羽毛球场地，可用于课程、训练和社团活动。",
        "open_time": time(7, 0),
        "close_time": time(22, 0),
        "status": "OPEN",
        "facilities": ("空调", "网络", "饮水机", "无障碍通道"),
    },
    {
        "name": "演示：大学生活动中心报告厅",
        "category": "报告厅",
        "location": "大学生活动中心二层",
        "capacity": 200,
        "description": "适合专题讲座、文艺汇演、答辩和大型学生活动。",
        "open_time": time(8, 0),
        "close_time": time(22, 0),
        "status": "OPEN",
        "facilities": ("投影仪", "音响", "麦克风", "舞台灯光", "空调", "网络", "无障碍通道"),
    },
    {
        "name": "演示：东操场草坪",
        "category": "体育场地",
        "location": "东操场中央草坪",
        "capacity": 500,
        "description": "用于大型户外活动、运动会和校园文化节的开放草坪。",
        "open_time": time(6, 0),
        "close_time": time(22, 0),
        "status": "OPEN",
        "facilities": ("音响", "麦克风", "舞台灯光", "饮水机"),
    },
    {
        "name": "演示：科创路演厅",
        "category": "报告厅",
        "location": "创新创业中心一层",
        "capacity": 120,
        "description": "配备路演屏幕和扩声系统，适合项目展示与创新竞赛。",
        "open_time": time(8, 0),
        "close_time": time(22, 0),
        "status": "OPEN",
        "facilities": ("投影仪", "白板", "音响", "麦克风", "网络", "可移动桌椅"),
    },
    {
        "name": "演示：艺术楼合唱排练室",
        "category": "排练室",
        "location": "艺术楼二层 208",
        "capacity": 50,
        "description": "面向合唱团和音乐社日常排练的专业空间。",
        "open_time": time(8, 0),
        "close_time": time(21, 30),
        "status": "OPEN",
        "facilities": ("钢琴", "音响", "空调", "饮水机", "可移动桌椅"),
    },
    {
        "name": "演示：设备检修中的舞蹈房",
        "category": "排练室",
        "location": "艺术楼三层 306",
        "capacity": 30,
        "description": "当前正在检修灯光设备，用于展示维护状态。",
        "open_time": time(8, 0),
        "close_time": time(21, 0),
        "status": "MAINTENANCE",
        "facilities": ("音响", "空调", "舞台灯光"),
    },
    {
        "name": "演示：临时旧活动室",
        "category": "临时场地",
        "location": "综合楼地下一层",
        "capacity": 20,
        "description": "用于展示停用场地和历史分类的管理效果。",
        "open_time": time(8, 0),
        "close_time": time(20, 0),
        "status": "DISABLED",
        "facilities": ("饮水机",),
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
                "status": status,
            },
        )
        for name, description, sort_order, status in DEMO_CATEGORIES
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
                status=definition.get("status", VenueStatus.OPEN.value),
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

