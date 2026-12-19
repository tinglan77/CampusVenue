from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.password import get_password_hash, verify_password
from app.models import Role, User
from app.models.user import UserStatus
from app.schemas.user import UserRegister

USER_ROLE_CODE = "USER"


class AuthServiceError(Exception):
    """Base class for expected authentication service failures."""


class UsernameAlreadyExistsError(AuthServiceError):
    """The requested username already exists."""


class RequiredRoleNotFoundError(AuthServiceError):
    """The fixed public registration role has not been initialized."""


class RegistrationPersistenceError(AuthServiceError):
    """An unexpected integrity failure occurred while registering a user."""


class AuthenticationFailedError(AuthServiceError):
    """Credentials are invalid or the account may not sign in."""


def _username_exists(session: Session, username: str) -> bool:
    user_id = session.scalar(select(User.id).where(User.username == username))
    return user_id is not None


def _is_duplicate_username_error(error: IntegrityError) -> bool:
    original = error.orig
    detail = str(original).lower()
    error_number = original.args[0] if original.args else None
    return error_number == 1062 and "uq_users_username" in detail


def register_user(session: Session, registration: UserRegister) -> User:
    """Create an active public user with the fixed USER role."""
    user_role = session.scalar(
        select(Role).where(Role.code == USER_ROLE_CODE)
    )
    if user_role is None:
        raise RequiredRoleNotFoundError()
    if _username_exists(session, registration.username):
        raise UsernameAlreadyExistsError()

    user = User(
        username=registration.username,
        password_hash=get_password_hash(registration.password),
        real_name=registration.real_name,
        student_no=registration.student_no,
        email=str(registration.email) if registration.email is not None else None,
        phone=registration.phone,
        role=user_role,
        status=UserStatus.ACTIVE.value,
    )
    session.add(user)
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        if _is_duplicate_username_error(error):
            raise UsernameAlreadyExistsError() from None
        raise RegistrationPersistenceError() from None

    session.refresh(user)
    return user


def authenticate_user(
    session: Session,
    username: str,
    password: str,
) -> User:
    """Validate credentials and return an enabled user with its role loaded."""
    normalized_username = username.strip()
    user = session.scalar(
        select(User)
        .options(selectinload(User.role))
        .where(User.username == normalized_username)
    )
    if user is None:
        raise AuthenticationFailedError()

    password_is_valid = verify_password(password, user.password_hash)
    if not password_is_valid or user.status != UserStatus.ACTIVE.value:
        raise AuthenticationFailedError()
    return user


def get_user_for_authentication(session: Session, user_id: int) -> User | None:
    """Fetch the latest account state and role for every protected request."""
    if user_id <= 0:
        return None
    return session.scalar(
        select(User)
        .options(selectinload(User.role))
        .where(User.id == user_id)
    )

