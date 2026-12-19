from sqlalchemy import func, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.models import Reservation, ReservationStatus, Role, User
from app.models.user import UserStatus
from app.schemas.admin_user import UserReservationOverview
from app.schemas.venue import PageResponse
from app.services.reservation_service import (
    ReservationConflictError,
    ReservationPersistenceError,
    ReservationValidationError,
)
from app.services.resource_errors import ResourceNotFoundError

USER_SORT_OPTIONS = {
    "created_at_desc": (User.created_at.desc(),),
    "created_at_asc": (User.created_at.asc(),),
    "username_asc": (User.username.asc(),),
}


def list_admin_users(
    session: Session,
    *,
    page: int,
    page_size: int,
    keyword: str | None = None,
    role_code: str | None = None,
    status: str | None = None,
    sort_by: str = "created_at_desc",
) -> PageResponse:
    sort_clauses = USER_SORT_OPTIONS.get(sort_by)
    if sort_clauses is None:
        raise ReservationValidationError("不支持的排序方式")
    filters = []
    if keyword and (normalized := keyword.strip()):
        filters.append(
            or_(
                User.username.contains(normalized, autoescape=True),
                User.real_name.contains(normalized, autoescape=True),
                User.student_no.contains(normalized, autoescape=True),
            )
        )
    if role_code:
        normalized_role = role_code.upper()
        if normalized_role not in {"USER", "ADMIN"}:
            raise ReservationValidationError("不支持的角色")
        filters.append(Role.code == normalized_role)
    if status:
        try:
            parsed_status = UserStatus(status.upper())
        except ValueError:
            raise ReservationValidationError("不支持的账号状态") from None
        filters.append(User.status == parsed_status.value)

    total = session.scalar(
        select(func.count())
        .select_from(User)
        .join(Role, Role.id == User.role_id)
        .where(*filters)
    ) or 0
    items = list(
        session.scalars(
            select(User)
            .join(Role, Role.id == User.role_id)
            .options(joinedload(User.role))
            .where(*filters)
            .order_by(*sort_clauses, User.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    total_pages = (total + page_size - 1) // page_size if total else 0
    return PageResponse(
        items=items,
        page=page,
        page_size=page_size,
        total=total,
        total_pages=total_pages,
    )


def reservation_stats_for_user(session: Session, user_id: int) -> UserReservationOverview:
    counts = {
        status: count
        for status, count in session.execute(
            select(Reservation.status, func.count())
            .where(Reservation.user_id == user_id)
            .group_by(Reservation.status)
        )
    }
    return UserReservationOverview(
        total=sum(counts.values()),
        pending=counts.get("PENDING", 0),
        approved=counts.get("APPROVED", 0),
        rejected=counts.get("REJECTED", 0),
        cancelled=counts.get("CANCELLED", 0),
        completed=counts.get("COMPLETED", 0),
    )


def get_admin_user(session: Session, user_id: int) -> tuple[User, UserReservationOverview]:
    user = session.scalar(
        select(User).options(joinedload(User.role)).where(User.id == user_id)
    )
    if user is None:
        raise ResourceNotFoundError("用户不存在")
    return user, reservation_stats_for_user(session, user.id)


def _lock_active_admins(session: Session) -> list[int]:
    return list(
        session.scalars(
            select(User.id)
            .join(Role, Role.id == User.role_id)
            .where(
                Role.code == "ADMIN",
                User.status == UserStatus.ACTIVE.value,
            )
            .order_by(User.id.asc())
            .with_for_update()
        )
    )


def _lock_target_user(session: Session, user_id: int) -> User | None:
    return session.scalar(
        select(User)
        .options(joinedload(User.role))
        .where(User.id == user_id)
        .with_for_update()
    )


def update_user_status(
    session: Session,
    current_admin_id: int,
    user_id: int,
    new_status: UserStatus,
) -> User:
    if current_admin_id == user_id:
        raise ReservationConflictError("不能修改自己的账号状态")
    role_code = session.scalar(
        select(Role.code)
        .join(User, User.role_id == Role.id)
        .where(User.id == user_id)
    )
    if role_code is None:
        raise ResourceNotFoundError("用户不存在")

    if role_code == "ADMIN" and new_status == UserStatus.DISABLED:
        active_admin_ids = _lock_active_admins(session)
        if len(active_admin_ids) <= 1 and user_id in active_admin_ids:
            session.rollback()
            raise ReservationConflictError("不能停用最后一个有效管理员")
    target = _lock_target_user(session, user_id)
    if target is None:
        session.rollback()
        raise ResourceNotFoundError("用户不存在")

    target.status = new_status.value
    try:
        session.commit()
    except SQLAlchemyError:
        session.rollback()
        raise ReservationPersistenceError("更新账号状态失败") from None
    refreshed = session.scalar(
        select(User).options(joinedload(User.role)).where(User.id == target.id)
    )
    if refreshed is None:
        raise ResourceNotFoundError("用户不存在")
    return refreshed


def update_user_role(
    session: Session,
    current_admin_id: int,
    user_id: int,
    role_code: str,
) -> User:
    if current_admin_id == user_id:
        raise ReservationConflictError("不能修改自己的角色")
    current_role_code = session.scalar(
        select(Role.code)
        .join(User, User.role_id == Role.id)
        .where(User.id == user_id)
    )
    if current_role_code is None:
        raise ResourceNotFoundError("用户不存在")

    if current_role_code == "ADMIN" and role_code != "ADMIN":
        active_admin_ids = _lock_active_admins(session)
        if len(active_admin_ids) <= 1 and user_id in active_admin_ids:
            session.rollback()
            raise ReservationConflictError("不能降级最后一个有效管理员")

    target = _lock_target_user(session, user_id)
    if target is None:
        session.rollback()
        raise ResourceNotFoundError("用户不存在")
    role = session.scalar(select(Role).where(Role.code == role_code))
    if role is None:
        session.rollback()
        raise ReservationConflictError("目标角色不存在")
    if target.role_id == role.id:
        session.rollback()
        raise ReservationConflictError("用户已经拥有该角色")
    target.role_id = role.id
    try:
        session.commit()
    except SQLAlchemyError:
        session.rollback()
        raise ReservationPersistenceError("更新用户角色失败") from None
    session.expire_all()
    refreshed = session.scalar(
        select(User).options(joinedload(User.role)).where(User.id == target.id)
    )
    if refreshed is None:
        raise ResourceNotFoundError("用户不存在")
    return refreshed

