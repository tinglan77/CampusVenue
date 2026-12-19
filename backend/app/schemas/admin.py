from pydantic import BaseModel

from app.schemas.user import UserResponse


class AdminDashboardResponse(BaseModel):
    message: str
    user: UserResponse

