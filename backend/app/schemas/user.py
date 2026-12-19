from datetime import datetime
from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
)

from app.core.password import MAX_PASSWORD_BYTES
from app.models.user import UserStatus


class RoleSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str


class UserRegister(BaseModel):
    """Public registration data; privileged fields are deliberately absent."""

    model_config = ConfigDict(extra="forbid")

    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=8)
    real_name: str | None = Field(default=None, max_length=50)
    student_no: str | None = Field(default=None, max_length=32)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=20)

    @field_validator("username", mode="before")
    @classmethod
    def trim_username(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value

    @field_validator("username")
    @classmethod
    def reject_username_whitespace(cls, value: str) -> str:
        if any(character.isspace() for character in value):
            raise ValueError("用户名不能包含空白字符")
        return value

    @field_validator("password")
    @classmethod
    def validate_password_bytes(cls, value: str) -> str:
        try:
            byte_length = len(value.encode("utf-8"))
        except UnicodeEncodeError:
            raise ValueError("密码包含无法安全编码的字符") from None
        if byte_length > MAX_PASSWORD_BYTES:
            raise ValueError(
                f"密码的 UTF-8 编码不能超过 {MAX_PASSWORD_BYTES} 字节"
            )
        return value

    @field_validator("real_name", "student_no", "email", "phone", mode="before")
    @classmethod
    def blank_optional_value_to_none(cls, value: Any) -> Any:
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value

    @field_validator("email")
    @classmethod
    def validate_email_database_length(cls, value: EmailStr | None) -> EmailStr | None:
        if value is not None and len(str(value)) > 100:
            raise ValueError("邮箱长度不能超过 100 个字符")
        return value


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    real_name: str | None
    student_no: str | None
    email: EmailStr | None
    phone: str | None
    status: UserStatus
    role: RoleSummary
    created_at: datetime
    updated_at: datetime

