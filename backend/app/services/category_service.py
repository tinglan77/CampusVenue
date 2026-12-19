from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Venue, VenueCategory
from app.models.venue_category import CategoryStatus
from app.schemas.venue import VenueCategoryCreate, VenueCategoryUpdate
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
    statement = select(VenueCategory.id).where(
        func.lower(VenueCategory.name) == name.lower()
    )
    if exclude_id is not None:
        statement = statement.where(VenueCategory.id != exclude_id)
    if session.scalar(statement) is not None:
        raise DuplicateResourceError("场地分类名称已存在")


def get_category(session: Session, category_id: int) -> VenueCategory:
    category = session.get(VenueCategory, category_id)
    if category is None:
        raise ResourceNotFoundError("场地分类不存在")
    return category


def list_public_categories(session: Session) -> list[VenueCategory]:
    return list(
        session.scalars(
            select(VenueCategory)
            .where(VenueCategory.status == CategoryStatus.ACTIVE.value)
            .order_by(
                VenueCategory.sort_order.asc(),
                VenueCategory.name.asc(),
                VenueCategory.id.asc(),
            )
        )
    )


def list_admin_categories(
    session: Session,
    *,
    page: int,
    page_size: int,
    keyword: str | None = None,
    status: CategoryStatus | None = None,
) -> PageResult[VenueCategory]:
    filters = []
    if keyword and (normalized_keyword := keyword.strip()):
        filters.append(
            VenueCategory.name.contains(normalized_keyword, autoescape=True)
        )
    if status is not None:
        filters.append(VenueCategory.status == status.value)

    total = session.scalar(
        select(func.count()).select_from(VenueCategory).where(*filters)
    ) or 0
    items = list(
        session.scalars(
            select(VenueCategory)
            .where(*filters)
            .order_by(
                VenueCategory.sort_order.asc(),
                VenueCategory.name.asc(),
                VenueCategory.id.asc(),
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return page_result(items, page, page_size, total)


def create_category(
    session: Session,
    payload: VenueCategoryCreate,
) -> VenueCategory:
    _ensure_unique_name(session, payload.name)
    category = VenueCategory(
        name=payload.name,
        description=payload.description,
        sort_order=payload.sort_order,
        status=payload.status.value,
    )
    session.add(category)
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if _integrity_kind(error) == 1062:
            raise DuplicateResourceError("场地分类名称已存在") from None
        raise ResourcePersistenceError("保存场地分类失败") from None
    session.refresh(category)
    return category


def update_category(
    session: Session,
    category_id: int,
    payload: VenueCategoryUpdate,
) -> VenueCategory:
    category = get_category(session, category_id)
    changes = payload.model_dump(exclude_unset=True)
    for field in ("name", "sort_order", "status"):
        if field in changes and changes[field] is None:
            raise InvalidResourceOperationError(f"{field} 不能设置为空")
    if "name" in changes:
        _ensure_unique_name(session, changes["name"], exclude_id=category.id)
        category.name = changes["name"]
    if "description" in changes:
        category.description = changes["description"]
    if "sort_order" in changes:
        category.sort_order = changes["sort_order"]
    if "status" in changes:
        category.status = changes["status"].value

    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if _integrity_kind(error) == 1062:
            raise DuplicateResourceError("场地分类名称已存在") from None
        raise ResourcePersistenceError("更新场地分类失败") from None
    session.refresh(category)
    return category


def delete_category(session: Session, category_id: int) -> None:
    category = get_category(session, category_id)
    venue_count = session.scalar(
        select(func.count())
        .select_from(Venue)
        .where(Venue.category_id == category.id)
    )
    if venue_count:
        raise ResourceInUseError("场地分类仍被场地使用，请先停用或迁移场地")

    session.delete(category)
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if _integrity_kind(error) == 1451:
            raise ResourceInUseError(
                "场地分类仍被场地使用，请先停用或迁移场地"
            ) from None
        raise ResourcePersistenceError("删除场地分类失败") from None

