import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine

from app.core.config import Settings

TEST_SECRET = "unit-test-only-jwt-secret-key-not-for-production-use"


def test_database_url_supports_special_characters_in_password() -> None:
    settings = Settings(
        _env_file=None,
        db_password="p@ss:/word?#",
        jwt_secret_key=TEST_SECRET,
    )

    test_engine = create_engine(settings.database_url)

    assert test_engine.url.password == "p@ss:/word?#"
    test_engine.dispose()


def test_jwt_settings_have_safe_expected_defaults() -> None:
    settings = Settings(_env_file=None, jwt_secret_key=TEST_SECRET)

    assert settings.jwt_algorithm == "HS256"
    assert settings.access_token_expire_minutes == 60
    assert TEST_SECRET not in repr(settings)


def test_jwt_secret_key_is_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


@pytest.mark.parametrize(
    "secret",
    [
        "too-short",
        "replace-with-a-random-secret-at-least-32-bytes",
    ],
)
def test_jwt_secret_key_rejects_short_or_placeholder_values(secret: str) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, jwt_secret_key=secret)


def test_jwt_configuration_rejects_unspecified_algorithm_or_lifetime() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            jwt_secret_key=TEST_SECRET,
            jwt_algorithm="HS512",
        )

    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            jwt_secret_key=TEST_SECRET,
            access_token_expire_minutes=0,
        )


