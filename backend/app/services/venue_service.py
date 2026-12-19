from collections.abc import Sequence

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.models import (
    Facility,
    Venue,
    VenueCategory,
    VenueFacility,
    VenueStatus,
)
from app.models.venue_category import CategoryStatus
from app.schemas.venue import VenueCreate, VenueUpdate
from app.services.resource_errors import (
    InvalidResourceOperationError,
    PageResult,
    ResourceNotFoundError,
    ResourcePersistenceError,
    page_result,
)

VENUE_SORT_OPTIONS = {
    "created_at_desc": (Venue.created_at.desc(),),
    "created_at_asc": (Venue.created_at.asc(),),
    "updated_at_desc": (Venue.updated_at.desc(),),
    "capacity_desc": (Venue.capacity.desc(),),
    "capacity_asc": (Venue.capacity.asc(),),
    "name_asc": (Venue.name.asc(),),
}


def _integrity_kind(error: IntegrityError) -> int | None:
    original = error.orig
    return original.args[0] if original.args else None


def _load_options():
    return (
        selectinload(Venue.category),
        selectinload(Venue.facility_links).selectinload(VenueFacility.facility),
    )


def _get_venue(
    session: Session,
    venue_id: int,
    *,
    public_only: bool = False,
) -> Venue | None:
    statement = select(Venue).options(*_load_options()).where(Venue.id == venue_id)
    if public_only:
        statement = statement.where(
            Venue.status == VenueStatus.OPEN.value,
            Venue.category.has(VenueCategory.status == CategoryStatus.ACTIVE.value),
        )
    return session.scalar(statement)


def get_public_venue(session: Session, venue_id: int) -> Venue:
    venue = _get_venue(session, venue_id, public_only=True)
    if venue is None:
        raise ResourceNotFoundError("场地不存在或暂不开放")
    return venue


def get_admin_venue(session: Session, venue_id: int) -> Venue:
    venue = _get_venue(session, venue_id)
    if venue is None:
        raise ResourceNotFoundError("场地不存在")
    return venue


def _sort_clauses(sort_by: str):
    clauses = VENUE_SORT_OPTIONS.get(sort_by)
    if clauses is None:
        raise InvalidResourceOperationError("不支持的排序方式")
    return clauses


def list_venues(
    session: Session,
    *,
    page: int,
    page_size: int,
    keyword: str | None = None,
    category_id: int | None = None,
    facility_id: int | None = None,
    status: VenueStatus | None = None,
    sort_by: str = "created_at_desc",
    public_only: bool = False,
) -> PageResult[Venue]:
    filters = []
    if public_only:
        filters.extend(
            [
                Venue.status == VenueStatus.OPEN.value,
                Venue.category.has(
                    VenueCategory.status == CategoryStatus.ACTIVE.value
                ),
            ]
        )
    elif status is not None:
        filters.append(Venue.status == status.value)

    if keyword and (normalized_keyword := keyword.strip()):
        filters.append(
            or_(
                Venue.name.contains(normalized_keyword, autoescape=True),
                Venue.location.contains(normalized_keyword, autoescape=True),
            )
        )
    if category_id is not None:
        filters.append(Venue.category_id == category_id)
    if facility_id is not None:
        filters.append(
            Venue.facility_links.any(VenueFacility.facility_id == facility_id)
        )

    total = session.scalar(
        select(func.count()).select_from(Venue).where(*filters)
    ) or 0
    items = list(
        session.scalars(
            select(Venue)
            .options(*_load_options())
            .where(*filters)
            .order_by(*_sort_clauses(sort_by), Venue.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return page_result(items, page, page_size, total)


def _require_usable_category(session: Session, category_id: int) -> VenueCategory:
    category = session.get(VenueCategory, category_id)
    if category is None:
        raise ResourceNotFoundError("场地分类不存在")
    if category.status != CategoryStatus.ACTIVE.value:
        raise InvalidResourceOperationError("不能使用已停用的场地分类")
    return category


def _resolve_facilities(
    session: Session,
    facility_ids: Sequence[int],
) -> list[Facility]:
    if not facility_ids:
        return []
    facilities = list(
        session.scalars(select(Facility).where(Facility.id.in_(facility_ids)))
    )
    if len(facilities) != len(facility_ids):
        raise ResourceNotFoundError("部分设施不存在")
    by_id = {facility.id: facility for facility in facilities}
    return [by_id[facility_id] for facility_id in facility_ids]


def _sync_facilities(
    session: Session,
    venue: Venue,
    facility_ids: Sequence[int],
) -> None:
    facilities = _resolve_facilities(session, facility_ids)
    requested_ids = {facility.id for facility in facilities}
    existing_by_id = {link.facility_id: link for link in venue.facility_links}

    for facility_id, link in existing_by_id.items():
        if facility_id not in requested_ids:
            session.delete(link)
    for facility in facilities:
        if facility.id not in existing_by_id:
            session.add(VenueFacility(venue=venue, facility=facility))


def _reload_venue(session: Session, venue_id: int) -> Venue:
    session.expire_all()
    venue = _get_venue(session, venue_id)
    if venue is None:
        raise ResourceNotFoundError("场地不存在")
    return venue


def create_venue(session: Session, payload: VenueCreate) -> Venue:
    category = _require_usable_category(session, payload.category_id)
    facilities = _resolve_facilities(session, payload.facility_ids)
    venue = Venue(
        category=category,
        name=payload.name,
        location=payload.location,
        capacity=payload.capacity,
        description=payload.description,
        image_url=payload.image_url,
        status=payload.status.value,
        open_time=payload.open_time,
        close_time=payload.close_time,
    )
    session.add(venue)
    try:
        session.flush()
        for facility in facilities:
            session.add(VenueFacility(venue=venue, facility=facility))
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if _integrity_kind(error) == 1452:
            raise ResourceNotFoundError("场地分类或设施不存在") from None
        raise InvalidResourceOperationError("场地数据不符合数据库约束") from None
    return _reload_venue(session, venue.id)


def update_venue(
    session: Session,
    venue_id: int,
    payload: VenueUpdate,
) -> Venue:
    venue = get_admin_venue(session, venue_id)
    changes = payload.model_dump(exclude_unset=True)
    non_nullable_fields = {
        "category_id",
        "name",
        "location",
        "capacity",
        "status",
        "open_time",
        "close_time",
    }
    if any(field in changes and changes[field] is None for field in non_nullable_fields):
        raise InvalidResourceOperationError("必填场地字段不能设置为空")

    facility_ids = changes.pop("facility_ids", None)
    facility_ids_provided = "facility_ids" in payload.model_fields_set

    if "category_id" in changes:
        venue.category = _require_usable_category(session, changes["category_id"])
    for field in ("name", "location", "capacity", "description", "image_url"):
        if field in changes:
            setattr(venue, field, changes[field])
    if "status" in changes:
        venue.status = changes["status"].value
    if "open_time" in changes:
        venue.open_time = changes["open_time"]
    if "close_time" in changes:
        venue.close_time = changes["close_time"]
    if venue.open_time >= venue.close_time:
        session.rollback()
        raise InvalidResourceOperationError("开放结束时间必须晚于开始时间")

    if facility_ids_provided:
        _sync_facilities(session, venue, facility_ids or [])

    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if _integrity_kind(error) == 1452:
            raise ResourceNotFoundError("场地分类或设施不存在") from None
        raise InvalidResourceOperationError("场地数据不符合数据库约束") from None
    return _reload_venue(session, venue.id)


def set_venue_facilities(
    session: Session,
    venue_id: int,
    facility_ids: Sequence[int],
) -> Venue:
    venue = get_admin_venue(session, venue_id)
    _sync_facilities(session, venue, facility_ids)
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        raise InvalidResourceOperationError("场地设施关联不合法") from None
    return _reload_venue(session, venue.id)


def disable_venue(session: Session, venue_id: int) -> Venue:
    """Logically disable a venue and preserve its historical row and links."""
    venue = get_admin_venue(session, venue_id)
    venue.status = VenueStatus.DISABLED.value
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise ResourcePersistenceError("停用场地失败") from None
    return _reload_venue(session, venue.id)

