from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.core.config import Settings
from app.core.exceptions import (
    ExpiredTokenError,
    InvalidTokenClaimError,
    InvalidTokenError,
    InvalidTokenSignatureError,
    MissingTokenClaimError,
)
from app.core.tokens import create_access_token, decode_access_token

TEST_SECRET = "unit-test-only-jwt-secret-key-not-for-production-use"


@pytest.fixture
def settings() -> Settings:
    return Settings(
        _env_file=None,
        jwt_secret_key=TEST_SECRET,
        access_token_expire_minutes=60,
    )


def _timestamps() -> tuple[int, int]:
    now = datetime.now(timezone.utc).replace(microsecond=0)
    return int(now.timestamp()), int((now + timedelta(minutes=60)).timestamp())


def test_token_is_created_and_decoded_with_required_claims(
    settings: Settings,
) -> None:
    token = create_access_token(42, settings=settings)

    payload = decode_access_token(token, settings=settings)

    assert payload["sub"] == "42"
    assert payload["exp"] - payload["iat"] == 3600
    assert isinstance(token, str)


def test_expired_token_has_distinct_error(settings: Settings) -> None:
    issued_at, _ = _timestamps()
    expired_token = jwt.encode(
        {"sub": "42", "iat": issued_at, "exp": issued_at - 1},
        TEST_SECRET,
        algorithm="HS256",
    )

    with pytest.raises(ExpiredTokenError):
        decode_access_token(expired_token, settings=settings)


def test_tampered_token_fails_signature_validation(settings: Settings) -> None:
    token = create_access_token(42, settings=settings)
    header, payload, signature = token.split(".")
    replacement = "A" if signature[0] != "A" else "B"
    tampered = f"{header}.{payload}.{replacement}{signature[1:]}"

    with pytest.raises(InvalidTokenSignatureError):
        decode_access_token(tampered, settings=settings)


def test_token_without_subject_has_distinct_error(settings: Settings) -> None:
    issued_at, expires_at = _timestamps()
    token = jwt.encode(
        {"iat": issued_at, "exp": expires_at},
        TEST_SECRET,
        algorithm="HS256",
    )

    with pytest.raises(MissingTokenClaimError):
        decode_access_token(token, settings=settings)


@pytest.mark.parametrize("token", ["", "not-a-token", "a.b.c"])
def test_malformed_tokens_use_unified_invalid_token_error(
    token: str,
    settings: Settings,
) -> None:
    with pytest.raises(InvalidTokenError):
        decode_access_token(token, settings=settings)


def test_non_positive_or_non_numeric_subject_is_rejected(
    settings: Settings,
) -> None:
    issued_at, expires_at = _timestamps()

    for subject in ("0", "-1", "not-a-user-id"):
        token = jwt.encode(
            {"sub": subject, "iat": issued_at, "exp": expires_at},
            TEST_SECRET,
            algorithm="HS256",
        )
        with pytest.raises(InvalidTokenClaimError):
            decode_access_token(token, settings=settings)


def test_unsigned_none_algorithm_is_rejected(settings: Settings) -> None:
    issued_at, expires_at = _timestamps()
    token = jwt.encode(
        {"sub": "1", "iat": issued_at, "exp": expires_at},
        key=None,
        algorithm="none",
    )

    with pytest.raises(InvalidTokenError):
        decode_access_token(token, settings=settings)

