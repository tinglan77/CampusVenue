from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.dependencies import get_current_user
from app.core.tokens import create_access_token
from app.db.session import get_db
from app.models import User
from app.schemas.auth import TokenResponse
from app.schemas.user import UserRegister, UserResponse
from app.services.auth_service import authenticate_user, register_user

router = APIRouter(prefix="/auth", tags=["认证"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="注册普通用户",
)
def register(
    registration: UserRegister,
    session: Annotated[Session, Depends(get_db)],
) -> User:
    return register_user(session, registration)


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="使用账号密码登录",
)
def login(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    session: Annotated[Session, Depends(get_db)],
) -> TokenResponse:
    user = authenticate_user(
        session,
        username=form_data.username,
        password=form_data.password,
    )
    settings = get_settings()
    access_token = create_access_token(user.id, settings=settings)
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.access_token_expire_minutes * 60,
    )


@router.get(
    "/me",
    response_model=UserResponse,
    summary="获取当前登录用户",
)
def read_current_user(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    return current_user

