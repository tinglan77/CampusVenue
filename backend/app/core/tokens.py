from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from jwt.exceptions import (
    ExpiredSignatureError,
    InvalidSignatureError,
    InvalidSubjectError,
    MissingRequiredClaimError,
)

from app.core.config import Settings, get_settings
from app.core.exceptions import (
    ExpiredTokenError,
    InvalidTokenClaimError,
    InvalidTokenError,
    InvalidTokenSignatureError,
    MissingTokenClaimError,
    TokenConfigurationError,
)

ALLOWED_JWT_ALGORITHMS = ("HS256",)
REQUIRED_TOKEN_CLAIMS = ("sub", "exp", "iat")


def _resolve_settings(settings: Settings | None) -> Settings:
    return settings if settings is not None else get_settings()


def _secret_and_algorithm(settings: Settings) -> tuple[str, str]:
    algorithm = settings.jwt_algorithm
    if algorithm not in ALLOWED_JWT_ALGORITHMS:
        raise TokenConfigurationError("不支持当前的 JWT 签名算法")
    return settings.jwt_secret_key.get_secret_value(), algorithm


def _positive_user_id(value: str) -> bool:
    return value.isascii() and value.isdigit() and int(value) > 0


def create_access_token(
    subject: int | str,
    *,
    expires_delta: timedelta | None = None,
    settings: Settings | None = None,
    now: datetime | None = None,
) -> str:
    """Create a signed HS256 access token for a positive user ID."""
    subject_value = str(subject)
    if not _positive_user_id(subject_value):
        raise InvalidTokenClaimError("sub 必须是正整数用户 ID")

    resolved_settings = _resolve_settings(settings)
    secret, algorithm = _secret_and_algorithm(resolved_settings)
    current_time = now if now is not None else datetime.now(timezone.utc)
    if current_time.tzinfo is None or current_time.utcoffset() is None:
        raise ValueError("now 必须包含时区信息")

    lifetime = (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=resolved_settings.access_token_expire_minutes)
    )
    if lifetime.total_seconds() < 1:
        raise ValueError("Token 有效期必须至少为 1 秒")

    issued_at = int(current_time.timestamp())
    payload = {
        "sub": subject_value,
        "iat": issued_at,
        "exp": int((current_time + lifetime).timestamp()),
    }
    return jwt.encode(payload, secret, algorithm=algorithm)


def decode_access_token(
    token: str,
    *,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Validate signature, expiration, required claims, and the user ID claim."""
    if not isinstance(token, str) or not token.strip():
        raise InvalidTokenError("访问令牌格式无效")

    resolved_settings = _resolve_settings(settings)
    secret, algorithm = _secret_and_algorithm(resolved_settings)
    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=[algorithm],
            options={
                "require": list(REQUIRED_TOKEN_CLAIMS),
                "verify_signature": True,
                "verify_exp": True,
                "verify_iat": True,
                "verify_sub": True,
            },
        )
    except ExpiredSignatureError:
        raise ExpiredTokenError("访问令牌已过期") from None
    except MissingRequiredClaimError:
        raise MissingTokenClaimError("访问令牌缺少必要字段") from None
    except InvalidSignatureError:
        raise InvalidTokenSignatureError("访问令牌签名无效") from None
    except InvalidSubjectError:
        raise InvalidTokenClaimError("访问令牌中的用户标识无效") from None
    except (TypeError, ValueError, jwt.InvalidTokenError):
        raise InvalidTokenError("访问令牌无效") from None

    subject = payload.get("sub")
    if not isinstance(subject, str) or not _positive_user_id(subject):
        raise InvalidTokenClaimError("访问令牌中的用户标识无效")
    for claim in ("exp", "iat"):
        value = payload.get(claim)
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise InvalidTokenClaimError(f"访问令牌中的 {claim} 无效")

    return payload

