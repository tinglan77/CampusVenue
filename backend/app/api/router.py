from fastapi import APIRouter

from app.api.v1.admin_resources import router as admin_resources_router
from app.api.v1.admin_reservations import router as admin_reservations_router
from app.api.v1.admin_users import router as admin_users_router
from app.api.v1.admin import router as admin_router
from app.api.v1.auth import router as auth_router
from app.api.v1.assistant import router as assistant_router
from app.api.v1.health import router as health_router
from app.api.v1.notices import admin_router as admin_notices_router
from app.api.v1.notices import router as notices_router
from app.api.v1.reservations import router as reservations_router
from app.api.v1.resources import router as resources_router
from app.api.v1.reviews import router as reviews_router
from app.api.v1.statistics import router as statistics_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(admin_router)
api_router.include_router(admin_resources_router)
api_router.include_router(admin_reservations_router)
api_router.include_router(admin_users_router)
api_router.include_router(resources_router)
api_router.include_router(reservations_router)
api_router.include_router(notices_router)
api_router.include_router(admin_notices_router)
api_router.include_router(reviews_router)
api_router.include_router(statistics_router)
api_router.include_router(assistant_router)
api_router.include_router(health_router, prefix="/health", tags=["健康检查"])

