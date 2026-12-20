from __future__ import annotations

from calendar import monthrange
from datetime import date, datetime, time, timedelta

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.core.password import MAX_PASSWORD_BYTES, get_password_hash, verify_password
from app.core.timezone import campus_now
from app.models import (
    AgentConversation,
    Notice,
    NoticeStatus,
    Reservation,
    ReservationStatus,
    Review,
    Role,
    User,
    UserStatus,
    Venue,
)
from app.models.role import Role as RoleModel
from app.schemas.assistant import Requirements, VenueRecommendation
from app.services import assistant_service
from app.services.demo_data_service import DEMO_VENUES, initialize_demo_data
from app.services.role_seed import initialize_roles

DEMO_RESERVATION_PURPOSE_PREFIX = "演示数据["
DEMO_LEGACY_PURPOSE_PREFIX = "演示预约："
DEMO_NOTICE_TITLE_PREFIX = "演示公告："
DEMO_ASSISTANT_TITLE = "演示对话：20 人智慧教室项目研讨"

DEMO_USERS = (
    {
        "username": "demo_resident",
        "password": "shared",
        "real_name": "林晓雨",
        "student_no": "2024001001",
        "email": "demo.resident@example.edu.cn",
        "phone": "13800001001",
        "status": UserStatus.ACTIVE.value,
        "created_days_ago": 160,
    },
    {
        "username": "demo_student",
        "password": "shared",
        "real_name": "陈思远",
        "student_no": "2024001002",
        "email": "demo.student@example.edu.cn",
        "phone": "13800001002",
        "status": UserStatus.ACTIVE.value,
        "created_days_ago": 135,
    },
    {
        "username": "demo_teacher",
        "password": "shared",
        "real_name": "周明远",
        "student_no": None,
        "email": "demo.teacher@example.edu.cn",
        "phone": "13800001003",
        "status": UserStatus.ACTIVE.value,
        "created_days_ago": 110,
    },
    {
        "username": "demo_club",
        "password": "shared",
        "real_name": "校园文化社",
        "student_no": "CLUB202401",
        "email": "demo.club@example.edu.cn",
        "phone": "13800001004",
        "status": UserStatus.ACTIVE.value,
        "created_days_ago": 90,
    },
    {
        "username": "demo_disabled",
        "password": "shared",
        "real_name": "停用演示账号",
        "student_no": "2023001099",
        "email": "demo.disabled@example.edu.cn",
        "phone": "13800001099",
        "status": UserStatus.DISABLED.value,
        "created_days_ago": 70,
    },
)

DEMO_NOTICES = (
    {
        "title": "演示公告：校园场地预约平台正式开放",
        "status": NoticeStatus.PUBLISHED.value,
        "created_days_ago": 18,
        "published_days_ago": 17,
        "content": (
            "校场通校园场地预约管理平台现已正式开放。师生可在线查看教室、会议室、"
            "体育场地、报告厅和排练室，并按日期与时段提交预约申请。\n\n"
            "提交预约后，请在我的预约中关注审核进度。审核通过后请按时到场并遵守场地管理规定；"
            "如行程发生变化，请及时取消预约以便其他师生使用。"
        ),
    },
    {
        "title": "演示公告：期末考试周自习与研讨空间延长开放",
        "status": NoticeStatus.PUBLISHED.value,
        "created_days_ago": 12,
        "published_days_ago": 11,
        "content": (
            "为满足期末考试周的复习与小组研讨需求，图书馆小组研讨室和部分多媒体教室将延长开放至 22:30。\n\n"
            "请使用平台提前预约，并在申请中如实填写人数及用途。研讨结束后请带走个人物品，关闭投影和空调。"
        ),
    },
    {
        "title": "演示公告：东区篮球场周末维护安排",
        "status": NoticeStatus.PUBLISHED.value,
        "created_days_ago": 8,
        "published_days_ago": 7,
        "content": (
            "东区篮球场将于本周末进行篮架检修和地面养护，维护期间暂停预约与开放。\n\n"
            "原计划在该时段活动的同学可改约西区羽毛球馆或其他体育场地。给您的安排带来不便，敬请谅解。"
        ),
    },
    {
        "title": "演示公告：学生社团活动场地申请指南",
        "status": NoticeStatus.PUBLISHED.value,
        "created_days_ago": 6,
        "published_days_ago": 5,
        "content": (
            "学生社团举办讲座、排练、路演或大型活动时，可在平台选择报告厅、排练室或活动中心场地。\n\n"
            "预约用途中请写明活动名称、参与人数和是否需要舞台设备。大型活动应预留设备调试时间，"
            "并在审核通过后按照校园安全管理要求使用场地。"
        ),
    },
    {
        "title": "演示公告：夏季场馆安全使用提醒",
        "status": NoticeStatus.PUBLISHED.value,
        "created_days_ago": 3,
        "published_days_ago": 2,
        "content": (
            "夏季气温较高，请在使用体育场馆和排练室时注意补水、适度休息，并保持安全出口畅通。\n\n"
            "离开场地前请检查电源、门窗和设备状态。如发现设施损坏，请及时向场馆管理员反馈。"
        ),
    },
    {
        "title": "演示公告：寒假期间场馆开放时间调整（草稿）",
        "status": NoticeStatus.DRAFT.value,
        "created_days_ago": 1,
        "published_days_ago": None,
        "content": (
            "寒假期间各场馆将执行新的开放时间，具体安排以学校最终通知为准。"
            "本公告目前为演示草稿，可在公告管理中编辑后发布。"
        ),
    },
    {
        "title": "演示公告：场地使用满意度调查（草稿）",
        "status": NoticeStatus.DRAFT.value,
        "created_days_ago": 2,
        "published_days_ago": None,
        "content": (
            "拟面向完成预约的师生开展场地使用满意度调查。草稿尚待补充问卷入口和开放时间。"
        ),
    },
    {
        "title": "演示公告：国庆假期场地开放安排（已归档）",
        "status": NoticeStatus.ARCHIVED.value,
        "created_days_ago": 75,
        "published_days_ago": 74,
        "content": (
            "国庆假期期间的场地开放安排已经结束。本公告保留为归档记录，用于展示公告归档与历史查询功能。"
        ),
    },
    {
        "title": "演示公告：旧预约系统升级说明（已归档）",
        "status": NoticeStatus.ARCHIVED.value,
        "created_days_ago": 120,
        "published_days_ago": 119,
        "content": (
            "旧预约系统已完成升级，相关入口停止使用。当前预约请统一通过校场通平台提交。"
        ),
    },
)

REVIEW_CONTENTS = (
    "场地和设备状态很好，预约时段安排合理，适合小组讨论。",
    "教室采光充足，投影清晰，空调和网络都能正常使用。",
    "工作人员指引清楚，活动开展顺利，下次还会继续预约。",
    "空间宽敞整洁，桌椅数量充足，签到和布置都很方便。",
    "整体体验不错，高峰时段入场稍慢，建议提前十分钟到场。",
    "灯光和音响效果符合预期，舞台设备调试过程也很顺畅。",
)


def _naive_now() -> datetime:
    return campus_now().replace(tzinfo=None)


def _validate_password(password: str) -> None:
    if not isinstance(password, str):
        raise ValueError("DEMO_USER_PASSWORD 必须是字符串")
    encoded = password.encode("utf-8")
    if len(encoded) < 8:
        raise ValueError("DEMO_USER_PASSWORD 至少需要 8 个字节")
    if len(encoded) > MAX_PASSWORD_BYTES:
        raise ValueError("DEMO_USER_PASSWORD 不能超过 72 个 UTF-8 字节")


def _month_start(current: date, months_back: int) -> date:
    year = current.year
    month = current.month - months_back
    while month <= 0:
        month += 12
        year -= 1
    return date(year, month, 1)


def _at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute))


def _ensure_admin(session: Session) -> User:
    admin = session.scalar(
        select(User)
        .join(RoleModel, RoleModel.id == User.role_id)
        .where(
            RoleModel.code == "ADMIN",
            User.status == UserStatus.ACTIVE.value,
        )
        .order_by(User.id.asc())
    )
    if admin is None:
        raise ValueError("请先使用 scripts/init_admin.py 创建有效管理员，再初始化完整演示数据")
    return admin


def _ensure_demo_users(
    session: Session,
    password: str,
    now: datetime,
) -> tuple[dict[str, User], int, int]:
    user_role = session.scalar(select(Role).where(Role.code == "USER"))
    if user_role is None:
        raise ValueError("USER 角色尚未初始化")

    users: dict[str, User] = {}
    created = 0
    passwords_set = 0
    for definition in DEMO_USERS:
        username = definition["username"]
        user = session.scalar(select(User).where(User.username == username))
        if user is None:
            user = User(
                username=username,
                password_hash=get_password_hash(password),
                role=user_role,
                created_at=now - timedelta(days=definition["created_days_ago"]),
            )
            session.add(user)
            created += 1
            passwords_set += 1
        elif not verify_password(password, user.password_hash):
            user.password_hash = get_password_hash(password)
            passwords_set += 1

        user.real_name = definition["real_name"]
        user.student_no = definition["student_no"]
        user.email = definition["email"]
        user.phone = definition["phone"]
        user.status = definition["status"]
        user.role = user_role
        session.flush()
        users[username] = user
    return users, created, passwords_set


def _diagnostic_specs(
    today: date,
    now: datetime,
    open_venue_names: list[str],
    active_demo_usernames: list[str],
) -> list[dict]:
    specs: list[dict] = []
    venue_count = len(open_venue_names)
    user_count = len(active_demo_usernames)
    venue_capacities = {
        definition["name"]: definition["capacity"] for definition in DEMO_VENUES
    }
    statuses = (
        ReservationStatus.COMPLETED.value,
        ReservationStatus.COMPLETED.value,
        ReservationStatus.COMPLETED.value,
        ReservationStatus.COMPLETED.value,
        ReservationStatus.REJECTED.value,
        ReservationStatus.CANCELLED.value,
    )
    time_ranges = ((8, 30, 10, 0), (10, 30, 12, 0), (14, 0, 15, 30), (16, 0, 17, 30), (18, 0, 19, 0), (10, 0, 11, 30))
    days = (3, 7, 11, 15, 19, 22)

    for months_back in range(5, 0, -1):
        anchor = _month_start(today, months_back)
        last_day = monthrange(anchor.year, anchor.month)[1]
        month_key = anchor.strftime("%Y-%m")
        for index, (day_number, status, hours) in enumerate(
            zip(days, statuses, time_ranges, strict=True)
        ):
            venue_name = open_venue_names[(months_back * 3 + index) % venue_count]
            username = active_demo_usernames[(months_back + index) % user_count]
            start_hour, start_minute, end_hour, end_minute = hours
            start_at = _at(anchor.replace(day=min(day_number, last_day)), start_hour, start_minute)
            end_at = _at(start_at.date(), end_hour, end_minute)
            reviewed = status != ReservationStatus.CANCELLED.value
            rating = None
            if status == ReservationStatus.COMPLETED.value and index != 2:
                rating = (5, 4, 3, 2)[(months_back + index) % 4]
            specs.append(
                {
                    "code": f"{month_key}-{index + 1:02d}",
                    "username": username,
                    "venue": venue_name,
                    "start_at": start_at,
                    "end_at": end_at,
                    "people_count": min(
                        8 + index * 3,
                        30,
                        venue_capacities[venue_name],
                    ),
                    "purpose": "课程研讨与小组展示" if index < 4 else "临时校园活动",
                    "status": status,
                    "created_at": start_at - timedelta(days=4),
                    "reviewed_at": start_at - timedelta(days=1) if reviewed else None,
                    "review_comment": (
                        "活动安排合理，审核通过。"
                        if status
                        in {
                            ReservationStatus.APPROVED.value,
                            ReservationStatus.COMPLETED.value,
                        }
                        else "材料信息不完整，请补充活动说明后重新申请。"
                        if status == ReservationStatus.REJECTED.value
                        else None
                    ),
                    "cancel_reason": (
                        "活动计划调整，主动取消预约。"
                        if status == ReservationStatus.CANCELLED.value
                        else None
                    ),
                    "rating": rating,
                    "review_content": REVIEW_CONTENTS[(months_back + index) % len(REVIEW_CONTENTS)]
                    if rating
                    else None,
                }
            )

    primary = "demo_resident"
    completed_day = today - timedelta(days=1)
    specs.extend(
        [
            {
                "code": "CURRENT-COMPLETED-REVIEWED",
                "username": primary,
                "venue": "演示：明德智慧教室",
                "start_at": _at(completed_day, 9),
                "end_at": _at(completed_day, 11),
                "people_count": 32,
                "purpose": "人工智能课程小组项目展示",
                "status": ReservationStatus.COMPLETED.value,
                "created_at": now - timedelta(days=7),
                "reviewed_at": now - timedelta(days=5),
                "review_comment": "活动内容清晰，同意使用。",
                "cancel_reason": None,
                "rating": 5,
                "review_content": "投影和白板效果很好，小组展示顺利完成。",
            },
            {
                "code": "CURRENT-COMPLETED-UNREVIEWED",
                "username": primary,
                "venue": "演示：图书馆小组研讨室",
                "start_at": _at(today - timedelta(days=2), 14),
                "end_at": _at(today - timedelta(days=2), 16),
                "people_count": 10,
                "purpose": "毕业论文中期讨论",
                "status": ReservationStatus.COMPLETED.value,
                "created_at": now - timedelta(days=8),
                "reviewed_at": now - timedelta(days=6),
                "review_comment": "同意预约，请保持安静。",
                "cancel_reason": None,
                "rating": None,
                "review_content": None,
            },
            {
                "code": "CURRENT-PENDING-PRIMARY",
                "username": primary,
                "venue": "演示：明德智慧教室",
                "start_at": _at(today + timedelta(days=2), 9),
                "end_at": _at(today + timedelta(days=2), 10),
                "people_count": 10,
                "purpose": "校园开放日",
                "status": ReservationStatus.PENDING.value,
                "created_at": now - timedelta(hours=6),
                "reviewed_at": None,
                "review_comment": None,
                "cancel_reason": None,
                "rating": None,
                "review_content": None,
            },
            {
                "code": "CURRENT-APPROVED-PRIMARY",
                "username": primary,
                "venue": "演示：西区羽毛球馆",
                "start_at": _at(today + timedelta(days=4), 16),
                "end_at": _at(today + timedelta(days=4), 18),
                "people_count": 20,
                "purpose": "院系羽毛球友谊赛",
                "status": ReservationStatus.APPROVED.value,
                "created_at": now - timedelta(days=2),
                "reviewed_at": now - timedelta(days=1),
                "review_comment": "场地可用，审核通过。",
                "cancel_reason": None,
                "rating": None,
                "review_content": None,
            },
            {
                "code": "CURRENT-REJECTED-PRIMARY",
                "username": primary,
                "venue": "演示：大学生活动中心报告厅",
                "start_at": _at(today - timedelta(days=4), 10),
                "end_at": _at(today - timedelta(days=4), 12),
                "people_count": 180,
                "purpose": "校外商业品牌推广活动",
                "status": ReservationStatus.REJECTED.value,
                "created_at": now - timedelta(days=7),
                "reviewed_at": now - timedelta(days=6),
                "review_comment": "活动性质不符合校园公共场地使用范围。",
                "cancel_reason": None,
                "rating": None,
                "review_content": None,
            },
            {
                "code": "CURRENT-CANCELLED-PRIMARY",
                "username": primary,
                "venue": "演示：行政楼第一会议室",
                "start_at": _at(today - timedelta(days=3), 15),
                "end_at": _at(today - timedelta(days=3), 17),
                "people_count": 18,
                "purpose": "学生组织负责人例会",
                "status": ReservationStatus.CANCELLED.value,
                "created_at": now - timedelta(days=8),
                "reviewed_at": now - timedelta(days=7),
                "review_comment": "同意使用。",
                "cancel_reason": "会议时间调整，改到线上召开。",
                "rating": None,
                "review_content": None,
            },
        ]
    )

    other_users = [name for name in active_demo_usernames if name != primary]
    future_venues = [name for name in open_venue_names if name != "演示：明德智慧教室"]
    for index in range(8):
        status = (
            ReservationStatus.PENDING.value
            if index < 4
            else ReservationStatus.APPROVED.value
        )
        lead_days = 1 + index
        start_hour = 8 + (index % 4) * 3
        start_at = _at(today + timedelta(days=lead_days), start_hour)
        end_at = start_at + timedelta(hours=2)
        specs.append(
            {
                "code": f"CURRENT-FUTURE-{index + 1:02d}",
                "username": other_users[index % len(other_users)],
                "venue": future_venues[index % len(future_venues)],
                "start_at": start_at,
                "end_at": end_at,
                "people_count": min(
                    12 + index * 4,
                    venue_capacities[future_venues[index % len(future_venues)]],
                ),
                "purpose": (
                    "创新创业项目路演"
                    if index % 3 == 0
                    else "社团日常排练"
                    if index % 3 == 1
                    else "课程教学研讨"
                ),
                "status": status,
                "created_at": now - timedelta(days=2),
                "reviewed_at": now - timedelta(days=1)
                if status == ReservationStatus.APPROVED.value
                else None,
                "review_comment": "时间与用途符合要求，审核通过。"
                if status == ReservationStatus.APPROVED.value
                else None,
                "cancel_reason": None,
                "rating": None,
                "review_content": None,
            }
        )
    return specs


def _ensure_reservations(
    session: Session,
    admin: User,
    users: dict[str, User],
    venues: dict[str, Venue],
    now: datetime,
) -> tuple[int, int]:
    open_venue_names = [
        definition["name"]
        for definition in DEMO_VENUES
        if definition.get("status", "OPEN") == "OPEN"
    ]
    active_users = [
        definition["username"]
        for definition in DEMO_USERS
        if definition["status"] == UserStatus.ACTIVE.value
    ]
    specs = _diagnostic_specs(now.date(), now, open_venue_names, active_users)
    created = 0
    reviews_created = 0

    for spec in specs:
        purpose = (
            f"{DEMO_LEGACY_PURPOSE_PREFIX}{spec['purpose']}"
            if spec["code"] == "CURRENT-PENDING-PRIMARY"
            else f"{DEMO_RESERVATION_PURPOSE_PREFIX}{spec['code']}]：{spec['purpose']}"
        )
        existing = session.scalar(
            select(Reservation.id).where(Reservation.purpose == purpose)
        )
        if existing is not None:
            continue

        status = spec["status"]
        reviewed = status in {
            ReservationStatus.APPROVED.value,
            ReservationStatus.REJECTED.value,
            ReservationStatus.COMPLETED.value,
        } or (
            status == ReservationStatus.CANCELLED.value
            and spec["reviewed_at"] is not None
        )
        reservation = Reservation(
            user=users[spec["username"]],
            venue=venues[spec["venue"]],
            start_at=spec["start_at"],
            end_at=spec["end_at"],
            people_count=spec["people_count"],
            purpose=purpose,
            status=status,
            reviewed_by=admin.id if reviewed else None,
            reviewed_at=spec["reviewed_at"] if reviewed else None,
            review_comment=spec["review_comment"],
            cancel_reason=spec["cancel_reason"],
            created_at=spec["created_at"],
        )
        session.add(reservation)
        session.flush()
        created += 1

        if (
            status == ReservationStatus.COMPLETED.value
            and spec["rating"] is not None
        ):
            reviewed_at = spec["end_at"] + timedelta(hours=2)
            review = Review(
                reservation_id=reservation.id,
                rating=spec["rating"],
                content=spec["review_content"],
                created_at=reviewed_at,
                updated_at=reviewed_at,
            )
            session.add(review)
            reviews_created += 1

    session.flush()
    return created, reviews_created


def _ensure_notices(
    session: Session,
    admin: User,
    now: datetime,
) -> int:
    created = 0
    for definition in DEMO_NOTICES:
        existing = session.scalar(
            select(Notice.id).where(Notice.title == definition["title"])
        )
        if existing is not None:
            continue
        created_at = now - timedelta(days=definition["created_days_ago"])
        published_at = (
            now - timedelta(days=definition["published_days_ago"])
            if definition["published_days_ago"] is not None
            else None
        )
        notice = Notice(
            title=definition["title"],
            content=definition["content"],
            status=definition["status"],
            created_by=admin.id,
            published_at=published_at,
            created_at=created_at,
            updated_at=published_at or created_at,
        )
        session.add(notice)
        created += 1
    session.flush()
    return created


def _ensure_assistant_conversation(
    session: Session,
    user: User,
    now: datetime,
) -> int:
    existing = session.scalar(
        select(AgentConversation.id).where(
            AgentConversation.user_id == user.id,
            AgentConversation.title == DEMO_ASSISTANT_TITLE,
        )
    )
    if existing is not None:
        return 0

    target_day = now.date() + timedelta(days=10)
    requirements = Requirements(
        date=target_day,
        start_time=time(14, 0),
        end_time=time(16, 0),
        duration_minutes=120,
        people_count=20,
        category_name="教室",
        required_facilities=["投影仪", "白板"],
        purpose="项目研讨",
    )
    recommendations, _metadata = assistant_service.search_real_venues(
        session,
        requirements,
        now=campus_now(),
    )
    recommendations = recommendations[:5]
    full_count = sum(1 for item in recommendations if item.fully_matched)
    status = "RECOMMENDATIONS_READY" if full_count else "NO_MATCH"
    assistant_text = (
        f"已从真实场地数据库找到 {full_count} 个完全符合要求的场地，"
        "你可以查看设施、容量和可用时段后选择合适场地。"
        if full_count
        else "暂时没有完全符合要求的场地，下面展示真实的部分匹配结果。"
    )
    created_at = now - timedelta(days=1)
    updated_at = now - timedelta(hours=3)
    conversation = AgentConversation(
        user_id=user.id,
        title=DEMO_ASSISTANT_TITLE,
        messages=[
            {
                "role": "user",
                "content": (
                    f"{target_day.month}月{target_day.day}日 14:00—16:00，"
                    "20 人，找有投影仪和白板的教室，用于项目研讨。"
                ),
                "created_at": (created_at.replace(tzinfo=campus_now().tzinfo)).isoformat(),
            },
            {
                "role": "assistant",
                "content": assistant_text,
                "created_at": (updated_at.replace(tzinfo=campus_now().tzinfo)).isoformat(),
            },
        ],
        requirements=requirements.model_dump(mode="json"),
        recommendations=[
            item.model_dump(mode="json")
            for item in recommendations
        ],
        pending_draft=None,
        last_status=status,
        created_at=created_at,
        updated_at=updated_at,
    )
    session.add(conversation)
    session.flush()
    return 1


def initialize_demo_showcase(session: Session, password: str) -> dict[str, int]:
    """Populate every user-facing feature with coherent, idempotent demo data."""
    _validate_password(password)
    initialize_roles(session)
    resources = initialize_demo_data(session)
    admin = _ensure_admin(session)
    now = _naive_now()
    users, users_created, passwords_set = _ensure_demo_users(
        session,
        password,
        now,
    )

    venues = {
        venue.name: venue
        for venue in session.scalars(
            select(Venue).where(Venue.name.in_([item["name"] for item in DEMO_VENUES]))
        )
    }
    reservations_created, reviews_created = _ensure_reservations(
        session,
        admin,
        users,
        venues,
        now,
    )
    notices_created = _ensure_notices(session, admin, now)
    conversations_created = _ensure_assistant_conversation(
        session,
        users["demo_resident"],
        now,
    )
    session.flush()
    return {
        "categories": resources["categories"],
        "facilities": resources["facilities"],
        "venues_created": resources["venues_created"],
        "venue_facility_links_created": resources["links_created"],
        "users_created": users_created,
        "passwords_updated": passwords_set,
        "reservations_created": reservations_created,
        "reviews_created": reviews_created,
        "notices_created": notices_created,
        "conversations_created": conversations_created,
    }


def cleanup_demo_showcase(session: Session) -> dict[str, int]:
    """Remove showcase records without deleting ordinary user business data."""
    usernames = [definition["username"] for definition in DEMO_USERS]
    user_ids = list(
        session.scalars(select(User.id).where(User.username.in_(usernames)))
    )
    reservation_ids = (
        list(
            session.scalars(
                select(Reservation.id).where(
                    Reservation.user_id.in_(user_ids),
                    or_(
                        Reservation.purpose.startswith(
                            DEMO_RESERVATION_PURPOSE_PREFIX,
                            autoescape=True,
                        ),
                        Reservation.purpose.startswith(
                            DEMO_LEGACY_PURPOSE_PREFIX,
                            autoescape=True,
                        ),
                    ),
                )
            )
        )
        if user_ids
        else []
    )

    reviews_removed = 0
    if reservation_ids:
        reviews_removed = session.execute(
            delete(Review).where(Review.reservation_id.in_(reservation_ids))
        ).rowcount or 0
        session.execute(
            delete(Reservation).where(Reservation.id.in_(reservation_ids))
        )

    conversations_removed = 0
    if user_ids:
        conversations_removed = session.execute(
            delete(AgentConversation).where(AgentConversation.user_id.in_(user_ids))
        ).rowcount or 0

    notices_removed = session.execute(
        delete(Notice).where(
            Notice.title.in_([definition["title"] for definition in DEMO_NOTICES])
        )
    ).rowcount or 0

    users_removed = 0
    for user_id in user_ids:
        in_use = session.scalar(
            select(func.count())
            .select_from(Reservation)
            .where(Reservation.user_id == user_id)
        )
        if not in_use:
            session.execute(delete(User).where(User.id == user_id))
            users_removed += 1
    session.flush()
    return {
        "reservations": len(reservation_ids),
        "reviews": reviews_removed,
        "notices": notices_removed,
        "conversations": conversations_removed,
        "users": users_removed,
    }
