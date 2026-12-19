from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from app.db.session import check_database_connection

router = APIRouter()


@router.get("", summary="检查后端服务状态")
def health_check() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "campus-venue-api",
        "message": "后端服务运行正常",
    }


@router.get(
    "/db",
    summary="检查数据库连接",
    response_model=None,
    responses={503: {"description": "数据库暂时不可用"}},
)
def database_health_check() -> dict[str, str] | JSONResponse:
    try:
        check_database_connection()
    except Exception:
        # Do not expose credentials, connection URLs, driver details or stack traces.
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "error",
                "database": "unavailable",
                "message": "数据库暂时不可用，请检查 MySQL 服务和连接配置",
            },
        )

    return {
        "status": "ok",
        "database": "connected",
        "message": "数据库连接正常",
    }

