from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.services.auth_service import (
    AuthenticationFailedError,
    RegistrationPersistenceError,
    RequiredRoleNotFoundError,
    UsernameAlreadyExistsError,
)
from app.services.resource_errors import (
    DuplicateResourceError,
    InvalidResourceOperationError,
    ResourceError,
    ResourceInUseError,
    ResourceNotFoundError,
    ResourcePersistenceError,
)
from app.services.reservation_service import (
    ReservationConflictError,
    ReservationPersistenceError,
    ReservationValidationError,
    VenueUnavailableError,
)


async def request_validation_error_handler(
    request: Request,
    error: RequestValidationError,
) -> JSONResponse:
    del request
    # Never include Pydantic's raw "input": it may contain a submitted password.
    safe_errors = [
        {
            "type": item.get("type", "value_error"),
            "loc": list(item.get("loc", ())),
            "msg": item.get("msg", "参数不合法"),
        }
        for item in error.errors()
    ]
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"detail": "请求参数不合法", "errors": safe_errors},
    )


async def authentication_failed_handler(
    request: Request,
    error: AuthenticationFailedError,
) -> JSONResponse:
    del request, error
    return JSONResponse(
        status_code=status.HTTP_401_UNAUTHORIZED,
        content={"detail": "用户名或密码错误"},
        headers={"WWW-Authenticate": "Bearer"},
    )


async def username_exists_handler(
    request: Request,
    error: UsernameAlreadyExistsError,
) -> JSONResponse:
    del request, error
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"detail": "用户名已被使用"},
    )


async def required_role_handler(
    request: Request,
    error: RequiredRoleNotFoundError,
) -> JSONResponse:
    del request, error
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "系统角色配置缺失，请联系管理员"},
    )


async def registration_persistence_handler(
    request: Request,
    error: RegistrationPersistenceError,
) -> JSONResponse:
    del request, error
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "注册暂时失败，请稍后重试"},
    )


async def unexpected_error_handler(
    request: Request,
    error: Exception,
) -> JSONResponse:
    del request, error
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "服务器内部错误，请稍后重试"},
    )


async def resource_error_handler(
    request: Request,
    error: ResourceError,
) -> JSONResponse:
    del request
    if isinstance(error, ResourceNotFoundError):
        status_code = status.HTTP_404_NOT_FOUND
    elif isinstance(error, (DuplicateResourceError, ResourceInUseError)):
        status_code = status.HTTP_409_CONFLICT
    elif isinstance(error, InvalidResourceOperationError):
        status_code = status.HTTP_400_BAD_REQUEST
    elif isinstance(error, ResourcePersistenceError):
        status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    else:
        status_code = status.HTTP_400_BAD_REQUEST
    return JSONResponse(status_code=status_code, content={"detail": error.detail})


def register_exception_handlers(application: FastAPI) -> None:
    application.add_exception_handler(
        RequestValidationError,
        request_validation_error_handler,
    )
    application.add_exception_handler(
        AuthenticationFailedError,
        authentication_failed_handler,
    )
    application.add_exception_handler(
        UsernameAlreadyExistsError,
        username_exists_handler,
    )
    application.add_exception_handler(
        RequiredRoleNotFoundError,
        required_role_handler,
    )
    application.add_exception_handler(
        RegistrationPersistenceError,
        registration_persistence_handler,
    )
    for error_type in (
        ResourceNotFoundError,
        DuplicateResourceError,
        ResourceInUseError,
        InvalidResourceOperationError,
        ResourcePersistenceError,
        ReservationValidationError,
        ReservationConflictError,
        VenueUnavailableError,
        ReservationPersistenceError,
    ):
        application.add_exception_handler(error_type, resource_error_handler)
    application.add_exception_handler(Exception, unexpected_error_handler)

