from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.models import Facility, Venue, VenueCategory, VenueFacility, VenueStatus
from app.models.venue_category import CategoryStatus
from app.schemas.venue import FacilityCreate, FacilityUpdate
from app.services.resource_errors import (
    DuplicateResourceError,
    InvalidResourceOperationError,
    PageResult,
    ResourceInUseError,
    ResourceNotFoundError,
    ResourcePersistenceError,
    page_result,
)


def _integrity_kind(error: IntegrityError) -> int | None:
    original = error.orig
    return original.args[0] if original.args else None


def _ensure_unique_name(
    session: Session,
    name: str,
    *,
    exclude_id: int | None = None,
) -> None:
    statement = select(Facility.id).where(func.lower(Facility.name) == name.lower())
    if exclude_id is not None:
        statement = statement.where(Facility.id != exclude_id)
    if session.scalar(statement) is not None:
        raise DuplicateResourceError("设施名称已存在")


def get_facility(session: Session, facility_id: int) -> Facility:
    facility = session.get(Facility, facility_id)
    if facility is None:
        raise ResourceNotFoundError("设施不存在")
    return facility


def list_public_facilities(session: Session) -> list[Facility]:
    return list(
        session.scalars(
            select(Facility)
            .join(VenueFacility, VenueFacility.facility_id == Facility.id)
            .join(Venue, Venue.id == VenueFacility.venue_id)
            .join(VenueCategory, VenueCategory.id == Venue.category_id)
            .where(
                Venue.status == VenueStatus.OPEN.value,
                VenueCategory.status == CategoryStatus.ACTIVE.value,
            )
            .distinct()
            .order_by(Facility.name.asc(), Facility.id.asc())
        )
    )


def list_admin_facilities(
    session: Session,
    *,
    page: int,
    page_size: int,
    keyword: str | None = None,
) -> PageResult[Facility]:
    filters = []
    if keyword and (normalized_keyword := keyword.strip()):
        filters.append(Facility.name.contains(normalized_keyword, autoescape=True))
    total = session.scalar(
        select(func.count()).select_from(Facility).where(*filters)
    ) or 0
    items = list(
        session.scalars(
            select(Facility)
            .where(*filters)
            .order_by(Facility.name.asc(), Facility.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return page_result(items, page, page_size, total)


def usage_counts(session: Session, facility_ids: list[int]) -> dict[int, int]:
    if not facility_ids:
        return {}
    rows = session.execute(
        select(VenueFacility.facility_id, func.count())
        .where(VenueFacility.facility_id.in_(facility_ids))
        .group_by(VenueFacility.facility_id)
    )
    return {facility_id: count for facility_id, count in rows}


def venues_using_facility(
    session: Session,
    facility_id: int,
) -> list[Venue]:
    return list(
        session.scalars(
            select(Venue)
            .join(VenueFacility, VenueFacility.venue_id == Venue.id)
            .where(VenueFacility.facility_id == facility_id)
            .order_by(Venue.name.asc(), Venue.id.asc())
        )
    )


def create_facility(session: Session, payload: FacilityCreate) -> Facility:
    _ensure_unique_name(session, payload.name)
    facility = Facility(name=payload.name, description=payload.description)
    session.add(facility)
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if _integrity_kind(error) == 1062:
            raise DuplicateResourceError("设施名称已存在") from None
        raise ResourcePersistenceError("保存设施失败") from None
    session.refresh(facility)
    return facility


def update_facility(
    session: Session,
    facility_id: int,
    payload: FacilityUpdate,
) -> Facility:
    facility = get_facility(session, facility_id)
    changes = payload.model_dump(exclude_unset=True)
    if "name" in changes:
        if changes["name"] is None:
            raise InvalidResourceOperationError("name 不能设置为空")
        _ensure_unique_name(session, changes["name"], exclude_id=facility.id)
        facility.name = changes["name"]
    if "description" in changes:
        facility.description = changes["description"]
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if _integrity_kind(error) == 1062:
            raise DuplicateResourceError("设施名称已存在") from None
        raise ResourcePersistenceError("更新设施失败") from None
    session.refresh(facility)
    return facility


def delete_facility(session: Session, facility_id: int) -> None:
    facility = get_facility(session, facility_id)
    usage_count = session.scalar(
        select(func.count())
        .select_from(VenueFacility)
        .where(VenueFacility.facility_id == facility.id)
    )
    if usage_count:
        raise ResourceInUseError("设施仍被场地使用，请先从场地中移除")

    session.delete(facility)
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if _integrity_kind(error) == 1451:
            raise ResourceInUseError("设施仍被场地使用，请先从场地中移除") from None
        raise ResourcePersistenceError("删除设施失败") from None

