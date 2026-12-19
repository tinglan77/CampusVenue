from sqlalchemy import func, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.core.timezone import campus_now, to_campus_naive
from app.models import Notice, NoticeStatus, User
from app.schemas.notice import NoticeCreate, NoticeUpdate
from app.schemas.venue import PageResponse
from app.services.reservation_service import (
    ReservationConflictError,
    ReservationPersistenceError,
    ReservationValidationError,
)
from app.services.resource_errors import ResourceNotFoundError

NOTICE_SORT_OPTIONS = {
    "updated_at_desc": (Notice.updated_at.desc(),),
    "created_at_desc": (Notice.created_at.desc(),),
    "published_at_desc": (Notice.published_at.desc(),),
    "title_asc": (Notice.title.asc(),),
}


def _page(items, page: int, page_size: int, total: int) -> PageResponse:
    return PageResponse(
        items=items,
        page=page,
        page_size=page_size,
        total=total,
        total_pages=(total + page_size - 1) // page_size if total else 0,
    )


def list_admin_notices(
    session: Session,
    *,
    page: int,
    page_size: int,
    keyword: str | None = None,
    status: NoticeStatus | None = None,
    sort_by: str = "updated_at_desc",
) -> PageResponse:
    sort_clauses = NOTICE_SORT_OPTIONS.get(sort_by)
    if sort_clauses is None:
        raise ReservationValidationError("不支持的排序方式")
    filters = []
    if keyword and (normalized := keyword.strip()):
        filters.append(Notice.title.contains(normalized, autoescape=True))
    if status is not None:
        filters.append(Notice.status == status.value)
    total = session.scalar(select(func.count()).select_from(Notice).where(*filters)) or 0
    items = list(
        session.scalars(
            select(Notice)
            .options(joinedload(Notice.creator))
            .where(*filters)
            .order_by(*sort_clauses, Notice.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return _page(items, page, page_size, total)


def list_public_notices(
    session: Session,
    *,
    page: int,
    page_size: int,
    keyword: str | None = None,
) -> PageResponse:
    filters = [Notice.status == NoticeStatus.PUBLISHED.value]
    if keyword and (normalized := keyword.strip()):
        filters.append(Notice.title.contains(normalized, autoescape=True))
    total = session.scalar(select(func.count()).select_from(Notice).where(*filters)) or 0
    items = list(
        session.scalars(
            select(Notice)
            .where(*filters)
            .order_by(Notice.published_at.desc(), Notice.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return _page(items, page, page_size, total)


def get_admin_notice(session: Session, notice_id: int) -> Notice:
    session.expire_all()
    notice = session.scalar(
        select(Notice)
        .options(joinedload(Notice.creator))
        .where(Notice.id == notice_id)
    )
    if notice is None:
        raise ResourceNotFoundError("公告不存在")
    return notice


def get_public_notice(session: Session, notice_id: int) -> Notice:
    notice = session.scalar(
        select(Notice).where(
            Notice.id == notice_id,
            Notice.status == NoticeStatus.PUBLISHED.value,
        )
    )
    if notice is None:
        raise ResourceNotFoundError("公告不存在或未发布")
    return notice


def create_notice(
    session: Session,
    current_admin: User,
    payload: NoticeCreate,
) -> Notice:
    notice = Notice(
        title=payload.title,
        content=payload.content,
        status=NoticeStatus.DRAFT.value,
        created_by=current_admin.id,
        creator=current_admin,
    )
    session.add(notice)
    try:
        session.commit()
    except SQLAlchemyError:
        session.rollback()
        raise ReservationPersistenceError("创建公告失败") from None
    return get_admin_notice(session, notice.id)


def _lock_notice(session: Session, notice_id: int) -> Notice:
    notice = session.scalar(
        select(Notice).where(Notice.id == notice_id).with_for_update()
    )
    if notice is None:
        session.rollback()
        raise ResourceNotFoundError("公告不存在")
    return notice


def update_notice(
    session: Session,
    notice_id: int,
    payload: NoticeUpdate,
) -> Notice:
    notice = _lock_notice(session, notice_id)
    if notice.status == NoticeStatus.ARCHIVED.value:
        session.rollback()
        raise ReservationConflictError("已归档公告不能编辑")
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(notice, field, value)
    try:
        session.commit()
    except SQLAlchemyError:
        session.rollback()
        raise ReservationPersistenceError("更新公告失败") from None
    return get_admin_notice(session, notice_id)


def transition_notice(
    session: Session,
    notice_id: int,
    action: str,
    *,
    now=None,
) -> Notice:
    notice = _lock_notice(session, notice_id)
    current = notice.status
    allowed = {
        "publish": {NoticeStatus.DRAFT.value: NoticeStatus.PUBLISHED.value},
        "unpublish": {NoticeStatus.PUBLISHED.value: NoticeStatus.DRAFT.value},
        "archive": {
            NoticeStatus.DRAFT.value: NoticeStatus.ARCHIVED.value,
            NoticeStatus.PUBLISHED.value: NoticeStatus.ARCHIVED.value,
        },
    }
    target = allowed.get(action, {}).get(current)
    if target is None:
        session.rollback()
        raise ReservationConflictError("当前公告状态不允许执行该操作")
    notice.status = target
    if action == "publish":
        current_time = now or campus_now()
        notice.published_at = to_campus_naive(current_time)
    elif action == "unpublish":
        notice.published_at = None
    try:
        session.commit()
    except SQLAlchemyError:
        session.rollback()
        raise ReservationPersistenceError("更新公告状态失败") from None
    return get_admin_notice(session, notice_id)


def delete_draft_notice(session: Session, notice_id: int) -> None:
    notice = _lock_notice(session, notice_id)
    if notice.status != NoticeStatus.DRAFT.value:
        session.rollback()
        raise ReservationConflictError("只能删除草稿公告")
    try:
        session.delete(notice)
        session.commit()
    except SQLAlchemyError:
        session.rollback()
        raise ReservationPersistenceError("删除公告失败") from None

