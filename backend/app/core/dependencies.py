from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import InvalidTokenError
from app.core.tokens import decode_access_token
from app.db.session import get_db
from app.models import User
from app.models.user import UserStatus
from app.services.auth_service import get_user_for_authentication

ADMIN_ROLE_CODE = "ADMIN"
oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl=f"{get_settings().api_v1_prefix}/auth/login",
    auto_error=False,
)


def authentication_exception() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="身份认证失败",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    token: Annotated[str | None, Depends(oauth2_scheme)],
    session: Annotated[Session, Depends(get_db)],
) -> User:
    """Resolve a bearer token to a current, enabled database user."""
    if not token:
        raise authentication_exception()

    try:
        payload = decode_access_token(token)
        subject = payload["sub"]
        if not isinstance(subject, str) or not subject.isascii():
            raise ValueError
        user_id = int(subject)
    except (InvalidTokenError, KeyError, TypeError, ValueError):
        raise authentication_exception() from None

    user = get_user_for_authentication(session, user_id)
    if user is None or user.status != UserStatus.ACTIVE.value:
        raise authentication_exception()
    return user


def require_admin(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Allow only users whose database role code is ADMIN."""
    if current_user.role.code != ADMIN_ROLE_CODE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="没有权限执行此操作",
        )
    return current_user

