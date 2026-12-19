from __future__ import annotations

from datetime import date, datetime, time, timedelta
import math

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.core.timezone import CAMPUS_TIMEZONE, campus_now, to_campus_naive
from app.models import (
    AgentConversation,
    Facility,
    Role,
    User,
    Venue,
    VenueCategory,
    VenueFacility,
    VenueStatus,
)
from app.models.venue_category import CategoryStatus
from app.schemas.assistant import (
    ConfirmReservationResponse,
    ConversationResponse,
    CreateDraftRequest,
    DraftResponse,
    RecommendationFacility,
    Requirements,
    ReservationDraft,
    SendMessageRequest,
    VenueRecommendation,
)
from app.schemas.reservation import ReservationCreate
from app.schemas.venue import PageResponse
from app.services import reservation_service
from app.services.ai_client import (
    AIUnavailableError,
    RequirementParser,
    get_requirement_parser,
)
from app.services.ai_requirements import (
    clarification_text,
    merge_requirements,
    requirement_issues,
)
from app.services.reservation_service import (
    ReservationConflictError,
    ReservationPersistenceError,
    ReservationValidationError,
)
from app.services.resource_errors import ResourceNotFoundError

MAX_PERSISTED_MESSAGES = 100
MAX_CONTEXT_MESSAGES = 20
DRAFT_TTL_MINUTES = 10
RECOMMENDATION_LIMIT = 5

FACILITY_SYNONYMS = {
    "投影": "投影仪",
    "投影设备": "投影仪",
    "麦克风": "音响",
    "扩音": "音响",
    "wifi": "网络",
    "无线网": "网络",
}


def _now_aware(now: datetime | None = None) -> datetime:
    if now is None:
        return campus_now()
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now 必须包含时区信息")
    return now.astimezone(CAMPUS_TIMEZONE)


def _append_message(
    conversation: AgentConversation,
    role: str,
    content: str,
    now: datetime,
) -> None:
    messages = list(conversation.messages or [])
    messages.append(
        {
            "role": role,
            "content": content,
            "created_at": now.isoformat(),
        }
    )
    conversation.messages = messages[-MAX_PERSISTED_MESSAGES:]
    conversation.updated_at = now.replace(tzinfo=None)


def _get_owned_conversation(
    session: Session,
    user_id: int,
    conversation_id: int,
    *,
    lock: bool = False,
) -> AgentConversation:
    statement = select(AgentConversation).where(
        AgentConversation.id == conversation_id,
        AgentConversation.user_id == user_id,
    )
    if lock:
        statement = statement.with_for_update()
    conversation = session.scalar(statement)
    if conversation is None:
        raise ResourceNotFoundError("对话不存在")
    return conversation


def _safe_requirements(conversation: AgentConversation) -> Requirements | None:
    if conversation.requirements is None:
        return None
    try:
        return Requirements.model_validate(conversation.requirements)
    except Exception:
        return Requirements()


def _missing_fields(conversation: AgentConversation, now: datetime) -> list[str]:
    requirements = _safe_requirements(conversation) or Requirements()
    return requirement_issues(requirements, now)[0]


def _serialize_conversation(
    conversation: AgentConversation,
    now: datetime | None = None,
) -> ConversationResponse:
    current = _now_aware(now)
    requirements = _safe_requirements(conversation)
    missing = (
        requirement_issues(requirements, current)[0]
        if requirements is not None
        else ["date", "start_time", "end_time", "people_count", "purpose"]
    )
    recommendations = [
        VenueRecommendation.model_validate(item)
        for item in (conversation.recommendations or [])
    ]
    draft = (
        ReservationDraft.model_validate(conversation.pending_draft)
        if conversation.pending_draft
        else None
    )
    last_assistant = next(
        (
            item["content"]
            for item in reversed(conversation.messages or [])
            if item.get("role") == "assistant"
        ),
        None,
    )
    clarification = (
        last_assistant if conversation.last_status == "NEEDS_CLARIFICATION" else None
    )
    return ConversationResponse(
        conversation_id=conversation.id,
        title=conversation.title,
        status=conversation.last_status,
        assistant_message=last_assistant,
        messages=conversation.messages or [],
        extracted_requirements=requirements,
        missing_fields=missing if requirements is not None else missing,
        clarification_question=clarification,
        recommendations=recommendations,
        pending_draft=draft,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
    )


def create_conversation(session: Session, current_user: User) -> ConversationResponse:
    conversation = AgentConversation(
        user_id=current_user.id,
        title="新预约对话",
        messages=[],
        last_status="NEW",
    )
    session.add(conversation)
    try:
        session.commit()
    except SQLAlchemyError:
        session.rollback()
        raise ReservationPersistenceError("创建对话失败") from None
    session.expire_all()
    return _serialize_conversation(_get_owned_conversation(session, current_user.id, conversation.id))


def list_conversations(
    session: Session,
    user_id: int,
    *,
    page: int,
    page_size: int,
) -> PageResponse:
    total = session.scalar(
        select(func.count())
        .select_from(AgentConversation)
        .where(AgentConversation.user_id == user_id)
    ) or 0
    items = list(
        session.scalars(
            select(AgentConversation)
            .where(AgentConversation.user_id == user_id)
            .order_by(AgentConversation.updated_at.desc(), AgentConversation.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return PageResponse(
        items=items,
        page=page,
        page_size=page_size,
        total=total,
        total_pages=(total + page_size - 1) // page_size if total else 0,
    )


def get_conversation(
    session: Session,
    user_id: int,
    conversation_id: int,
) -> ConversationResponse:
    return _serialize_conversation(
        _get_owned_conversation(session, user_id, conversation_id)
    )


def _normalize_name(value: str) -> str:
    return "".join(value.strip().lower().split())


def _resolve_category(
    requested_name: str | None,
    categories: list[VenueCategory],
) -> tuple[int | None, bool]:
    if not requested_name:
        return None, False
    normalized = _normalize_name(requested_name)
    exact = [
        category for category in categories if _normalize_name(category.name) == normalized
    ]
    candidates = exact or [
        category
        for category in categories
        if normalized in _normalize_name(category.name)
        or _normalize_name(category.name) in normalized
    ]
    if len(candidates) == 1:
        return candidates[0].id, False
    return None, True


def _resolve_facilities(
    requested_names: list[str],
    facilities: list[Facility],
) -> tuple[list[Facility], list[str]]:
    resolved: list[Facility] = []
    unresolved: list[str] = []
    for requested in requested_names:
        normalized = _normalize_name(requested)
        canonical = _normalize_name(FACILITY_SYNONYMS.get(requested, requested))
        exact = [
            facility
            for facility in facilities
            if _normalize_name(facility.name) in {normalized, canonical}
        ]
        candidates = exact or [
            facility
            for facility in facilities
            if canonical in _normalize_name(facility.name)
            or _normalize_name(facility.name) in canonical
        ]
        if len(candidates) == 1:
            if candidates[0].id not in {item.id for item in resolved}:
                resolved.append(candidates[0])
        else:
            unresolved.append(requested)
    return resolved, unresolved


def _availability_covers(
    session: Session,
    venue_id: int,
    start_at: datetime,
    end_at: datetime,
    now: datetime,
) -> bool:
    try:
        availability = reservation_service.get_venue_availability(
            session,
            venue_id,
            start_at.date(),
            now=now,
        )
    except Exception:
        return False
    return any(
        interval.start_at <= start_at and interval.end_at >= end_at
        for interval in availability["available"]
    )


def search_real_venues(
    session: Session,
    requirements: Requirements,
    now: datetime | None = None,
) -> tuple[list[VenueRecommendation], dict]:
    current = _now_aware(now)
    assert requirements.date is not None
    assert requirements.start_time is not None
    assert requirements.end_time is not None
    assert requirements.people_count is not None
    start_at = datetime.combine(requirements.date, requirements.start_time).replace(
        tzinfo=CAMPUS_TIMEZONE
    )
    end_at = datetime.combine(requirements.date, requirements.end_time).replace(
        tzinfo=CAMPUS_TIMEZONE
    )

    categories = list(
        session.scalars(
            select(VenueCategory).where(
                VenueCategory.status == CategoryStatus.ACTIVE.value
            )
        )
    )
    facilities = list(session.scalars(select(Facility).order_by(Facility.name.asc())))
    context = {
        "category_ids": {category.id: category.name for category in categories},
        "all_facilities": {facility.id: facility.name for facility in facilities},
    }
    category_id, category_unresolved = _resolve_category(
        requirements.category_name,
        categories,
    )
    resolved_facilities, unresolved_facilities = _resolve_facilities(
        requirements.required_facilities,
        facilities,
    )
    resolved_facility_ids = {facility.id for facility in resolved_facilities}

    venues = list(
        session.scalars(
            select(Venue)
            .options(
                selectinload(Venue.category),
                selectinload(Venue.facility_links).selectinload(VenueFacility.facility),
            )
            .where(Venue.status == VenueStatus.OPEN.value)
            .order_by(Venue.name.asc(), Venue.id.asc())
        )
    )
    scored: list[tuple[tuple, VenueRecommendation]] = []
    for venue in venues:
        if venue.category.status != CategoryStatus.ACTIVE.value:
            continue
        venue_facility_ids = {link.facility_id for link in venue.facility_links}
        category_ok = not category_unresolved and (
            category_id is None or venue.category_id == category_id
        )
        capacity_ok = venue.capacity >= requirements.people_count
        facilities_ok = (
            not unresolved_facilities
            and resolved_facility_ids.issubset(venue_facility_ids)
        )
        available_ok = _availability_covers(
            session,
            venue.id,
            start_at,
            end_at,
            current,
        )
        reasons = []
        mismatches = []
        if requirements.category_name:
            if category_unresolved:
                mismatches.append("没有唯一匹配的场地分类数据")
            elif category_ok:
                reasons.append(f"所属分类为{venue.category.name}，符合场地类型要求")
            else:
                mismatches.append(f"分类为{venue.category.name}，不符合{requirements.category_name}")
        else:
            reasons.append(f"所属分类为{venue.category.name}")
        if capacity_ok:
            reasons.append(
                f"可容纳 {venue.capacity} 人，满足 {requirements.people_count} 人需求"
            )
        else:
            mismatches.append(f"容量 {venue.capacity} 人，小于需求的 {requirements.people_count} 人")
        if requirements.required_facilities:
            if unresolved_facilities:
                mismatches.append(f"设施字典中找不到：{'、'.join(unresolved_facilities)}")
            elif facilities_ok:
                reasons.append(
                    f"配备所需设施：{'、'.join(item.name for item in resolved_facilities)}"
                )
            else:
                missing_names = [
                    facility.name
                    for facility in resolved_facilities
                    if facility.id not in venue_facility_ids
                ]
                mismatches.append(f"缺少设施：{'、'.join(missing_names)}")
        if available_ok:
            reasons.append(
                f"{requirements.date} {requirements.start_time.strftime('%H:%M')}—"
                f"{requirements.end_time.strftime('%H:%M')} 没有已占用预约"
            )
        else:
            mismatches.append("所选时段不在当前可用区间内")
        fully_matched = category_ok and capacity_ok and facilities_ok and available_ok
        recommendation = VenueRecommendation(
            venue_id=venue.id,
            venue_name=venue.name,
            category_name=venue.category.name,
            location=venue.location,
            capacity=venue.capacity,
            facilities=[
                RecommendationFacility(id=link.facility.id, name=link.facility.name)
                for link in sorted(venue.facility_links, key=lambda item: item.facility_id)
            ],
            start_at=start_at,
            end_at=end_at,
            fully_matched=fully_matched,
            match_level="FULL" if fully_matched else "PARTIAL",
            match_reasons=reasons,
            mismatches=mismatches,
            capacity_slack=(
                venue.capacity - requirements.people_count if capacity_ok else None
            ),
        )
        score = (
            0 if fully_matched else 1,
            len(mismatches),
            recommendation.capacity_slack
            if recommendation.capacity_slack is not None
            else math.inf,
            venue.name,
            venue.id,
        )
        scored.append((score, recommendation))
    scored.sort(key=lambda item: item[0])
    full = [item[1] for item in scored if item[1].fully_matched][:RECOMMENDATION_LIMIT]
    partial = (
        []
        if full
        else [item[1] for item in scored if not item[1].fully_matched][:RECOMMENDATION_LIMIT]
    )
    metadata = {
        "category_unresolved": category_unresolved,
        "unresolved_facilities": unresolved_facilities,
        "partial_count": len(partial),
    }
    return full or partial, metadata


def send_message(
    session: Session,
    current_user: User,
    conversation_id: int,
    payload: SendMessageRequest,
    *,
    parser: RequirementParser | None = None,
    now: datetime | None = None,
) -> ConversationResponse:
    current = _now_aware(now)
    conversation = _get_owned_conversation(
        session,
        current_user.id,
        conversation_id,
        lock=True,
    )
    _append_message(conversation, "user", payload.message, current)
    if conversation.title == "新预约对话":
        conversation.title = payload.message[:50]
    current_requirements = _safe_requirements(conversation)
    conversation.pending_draft = None
    try:
        active_parser = parser or get_requirement_parser()
        patch = active_parser.parse_requirements(
            message=payload.message,
            current=current_requirements,
            current_datetime=current,
        )
    except AIUnavailableError:
        conversation.last_status = "AI_UNAVAILABLE"
        conversation.recommendations = []
        response_message = "AI 助手当前不可用，请改用普通场地预约表单。你的其他预约功能不受影响。"
        _append_message(conversation, "assistant", response_message, current)
        session.commit()
        return _serialize_conversation(conversation, current)
    except Exception:
        conversation.last_status = "AI_UNAVAILABLE"
        conversation.recommendations = []
        response_message = "AI 需求解析失败，请稍后重试或改用普通预约表单。"
        _append_message(conversation, "assistant", response_message, current)
        session.commit()
        return _serialize_conversation(conversation, current)

    requirements = merge_requirements(current_requirements, patch)
    conversation.requirements = requirements.model_dump(mode="json")
    missing, ambiguities = requirement_issues(requirements, current)
    if missing or ambiguities:
        conversation.last_status = "NEEDS_CLARIFICATION"
        conversation.recommendations = []
        response_message = clarification_text(missing, ambiguities)
    else:
        recommendations, metadata = search_real_venues(session, requirements, current)
        conversation.recommendations = [
            item.model_dump(mode="json") for item in recommendations
        ]
        full_count = sum(1 for item in recommendations if item.fully_matched)
        if full_count:
            conversation.last_status = "RECOMMENDATIONS_READY"
            response_message = (
                f"根据真实场地与预约数据找到 {full_count} 个完全匹配的场地，"
                "请选择一个查看预约草稿。"
            )
        else:
            conversation.last_status = "NO_MATCH"
            details = []
            if metadata["category_unresolved"]:
                details.append("场地类型没有匹配到真实分类")
            if metadata["unresolved_facilities"]:
                details.append(
                    f"设施数据中找不到：{'、'.join(metadata['unresolved_facilities'])}"
                )
            if recommendations:
                response_message = (
                    "没有完全符合条件的场地"
                    + (f"（{'；'.join(details)}）" if details else "")
                    + "。下面仅列出真实的部分匹配场地，它们不符合全部条件。"
                )
            else:
                response_message = (
                    "当前没有符合条件的开放场地"
                    + (f"：{'；'.join(details)}" if details else "")
                    + "。可以放宽人数、设施、场地类型或调整时间后重试。"
                )
    _append_message(conversation, "assistant", response_message, current)
    session.commit()
    return _serialize_conversation(conversation, current)


def create_draft(
    session: Session,
    current_user: User,
    conversation_id: int,
    payload: CreateDraftRequest,
    *,
    now: datetime | None = None,
) -> DraftResponse:
    current = _now_aware(now)
    conversation = _get_owned_conversation(
        session,
        current_user.id,
        conversation_id,
        lock=True,
    )
    requirements = _safe_requirements(conversation)
    if requirements is None or requirement_issues(requirements, current)[0]:
        session.rollback()
        raise ReservationConflictError("当前需求尚不完整，不能生成草稿")
    recommendation = next(
        (
            VenueRecommendation.model_validate(item)
            for item in (conversation.recommendations or [])
            if item.get("venue_id") == payload.venue_id and item.get("fully_matched")
        ),
        None,
    )
    if recommendation is None:
        session.rollback()
        raise ReservationConflictError("所选场地不在当前有效推荐结果中")
    venue = session.scalar(
        select(Venue)
        .options(
            selectinload(Venue.category),
            selectinload(Venue.facility_links).selectinload(VenueFacility.facility),
        )
        .where(Venue.id == payload.venue_id)
    )
    if (
        venue is None
        or venue.status != VenueStatus.OPEN.value
        or venue.category.status != CategoryStatus.ACTIVE.value
    ):
        session.rollback()
        raise ReservationConflictError("所选场地当前不可预约，请重新检索")
    expires_at = current + timedelta(minutes=DRAFT_TTL_MINUTES)
    draft = ReservationDraft(
        venue_id=venue.id,
        venue_name=venue.name,
        category_name=venue.category.name,
        location=venue.location,
        facilities=[
            RecommendationFacility(id=link.facility.id, name=link.facility.name)
            for link in sorted(venue.facility_links, key=lambda item: item.facility_id)
        ],
        start_at=recommendation.start_at,
        end_at=recommendation.end_at,
        people_count=requirements.people_count,
        purpose=requirements.purpose,
        created_at=current,
        expires_at=expires_at,
    )
    conversation.pending_draft = draft.model_dump(mode="json")
    conversation.last_status = "DRAFT_READY"
    message = (
        f"已生成 {venue.name} 的预约草稿，请在 {DRAFT_TTL_MINUTES} 分钟内确认。"
        "草稿不会创建真实预约。"
    )
    _append_message(conversation, "assistant", message, current)
    session.commit()
    return DraftResponse(
        conversation_id=conversation.id,
        assistant_message=message,
        pending_draft=draft,
    )


def _restore_after_failed_confirm(
    session: Session,
    user_id: int,
    conversation_id: int,
    message: str,
    now: datetime,
) -> None:
    session.expire_all()
    conversation = _get_owned_conversation(
        session,
        user_id,
        conversation_id,
        lock=True,
    )
    conversation.pending_draft = None
    conversation.recommendations = []
    conversation.last_status = "NO_MATCH"
    _append_message(conversation, "assistant", message, now)
    session.commit()


def confirm_draft(
    session: Session,
    current_user: User,
    conversation_id: int,
    *,
    now: datetime | None = None,
) -> ConfirmReservationResponse:
    current = _now_aware(now)
    conversation = _get_owned_conversation(
        session,
        current_user.id,
        conversation_id,
        lock=True,
    )
    if not conversation.pending_draft:
        session.rollback()
        raise ReservationConflictError("当前没有可确认的预约草稿")
    try:
        draft = ReservationDraft.model_validate(conversation.pending_draft)
    except Exception:
        conversation.pending_draft = None
        session.commit()
        raise ReservationConflictError("预约草稿无效，请重新选择场地") from None
    if draft.expires_at <= current:
        conversation.pending_draft = None
        conversation.recommendations = []
        conversation.last_status = "NO_MATCH"
        _append_message(
            conversation,
            "assistant",
            "预约草稿已过期，请重新发送需求或修改条件后选择场地。",
            current,
        )
        session.commit()
        raise ReservationConflictError("预约草稿已过期，请重新检索")

    payload = ReservationCreate(
        start_at=draft.start_at,
        end_at=draft.end_at,
        people_count=draft.people_count,
        purpose=draft.purpose,
    )
    try:
        reservation = reservation_service.create_reservation(
            session,
            current_user,
            draft.venue_id,
            payload,
            now=current,
            commit=False,
        )
    except (
        ReservationConflictError,
        ReservationValidationError,
        ResourceNotFoundError,
    ) as error:
        _restore_after_failed_confirm(
            session,
            current_user.id,
            conversation_id,
            f"确认失败：{error.detail}。草稿已失效，请重新检索可用场地。",
            current,
        )
        raise

    reloaded_conversation = _get_owned_conversation(
        session,
        current_user.id,
        conversation_id,
        lock=True,
    )
    reloaded_conversation.pending_draft = None
    reloaded_conversation.recommendations = []
    reloaded_conversation.last_status = "RESERVATION_CONFIRMED"
    message = f"预约已提交成功，预约编号 #{reservation.id}，当前状态为 PENDING（待审核）。"
    _append_message(reloaded_conversation, "assistant", message, current)
    try:
        session.commit()
    except SQLAlchemyError:
        session.rollback()
        raise ReservationPersistenceError("确认预约失败，请稍后重试") from None
    return ConfirmReservationResponse(
        conversation_id=conversation_id,
        reservation_id=reservation.id,
        reservation_status="PENDING",
        assistant_message=message,
    )


def cancel_draft(
    session: Session,
    current_user: User,
    conversation_id: int,
    *,
    now: datetime | None = None,
) -> dict:
    current = _now_aware(now)
    conversation = _get_owned_conversation(
        session,
        current_user.id,
        conversation_id,
        lock=True,
    )
    had_draft = conversation.pending_draft is not None
    conversation.pending_draft = None
    if had_draft:
        conversation.last_status = (
            "RECOMMENDATIONS_READY"
            if conversation.recommendations
            else "NEEDS_CLARIFICATION"
        )
        message = "预约草稿已取消。真实预约记录未受影响。"
    else:
        message = "当前没有待确认预约草稿。"
    _append_message(conversation, "assistant", message, current)
    session.commit()
    return {
        "conversation_id": conversation.id,
        "status": conversation.last_status,
        "assistant_message": message,
    }

