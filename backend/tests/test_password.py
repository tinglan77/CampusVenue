import pytest

from app.core.exceptions import PasswordLengthError, PasswordValidationError
from app.core.password import get_password_hash, verify_password


def test_password_hash_succeeds_and_does_not_contain_plaintext() -> None:
    password = "CampusVenue-Strong-Password-2026!"

    hashed = get_password_hash(password)

    assert hashed.startswith("$2b$")
    assert hashed != password
    assert password not in hashed


def test_correct_password_verifies() -> None:
    password = "correct-password"
    hashed = get_password_hash(password)

    assert verify_password(password, hashed) is True


def test_wrong_password_returns_false() -> None:
    hashed = get_password_hash("correct-password")

    assert verify_password("wrong-password", hashed) is False


def test_same_password_gets_different_salted_hashes() -> None:
    password = "same-password"

    first_hash = get_password_hash(password)
    second_hash = get_password_hash(password)

    assert first_hash != second_hash
    assert verify_password(password, first_hash) is True
    assert verify_password(password, second_hash) is True


def test_password_over_bcrypt_byte_limit_is_rejected() -> None:
    password = "密" * 25  # 75 bytes in UTF-8

    with pytest.raises(PasswordLengthError):
        get_password_hash(password)


def test_verification_fails_closed_for_long_empty_or_malformed_values() -> None:
    valid_hash = get_password_hash("valid-password")

    assert verify_password("密" * 25, valid_hash) is False
    assert verify_password("", valid_hash) is False
    assert verify_password("valid-password", "not-a-bcrypt-hash") is False


def test_empty_password_is_rejected_when_hashing() -> None:
    with pytest.raises(PasswordValidationError):
        get_password_hash("")

