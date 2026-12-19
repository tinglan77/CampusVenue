import bcrypt

from app.core.exceptions import (
    PasswordHashingError,
    PasswordLengthError,
    PasswordValidationError,
)

MAX_PASSWORD_BYTES = 72
BCRYPT_ROUNDS = 12


def _encode_password(password: str) -> bytes:
    if not isinstance(password, str):
        raise PasswordValidationError("密码必须是字符串")
    if not password:
        raise PasswordValidationError("密码不能为空")

    try:
        encoded = password.encode("utf-8")
    except UnicodeEncodeError:
        raise PasswordValidationError("密码包含无法安全编码的字符") from None
    if len(encoded) > MAX_PASSWORD_BYTES:
        raise PasswordLengthError(
            f"密码的 UTF-8 编码不能超过 {MAX_PASSWORD_BYTES} 字节"
        )
    return encoded


def get_password_hash(password: str) -> str:
    """Hash a password with bcrypt and a unique random salt."""
    password_bytes = _encode_password(password)
    try:
        hashed = bcrypt.hashpw(
            password_bytes,
            bcrypt.gensalt(rounds=BCRYPT_ROUNDS),
        )
    except Exception:
        raise PasswordHashingError("密码哈希处理失败") from None
    return hashed.decode("ascii")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Return False for mismatches and malformed values without leaking errors."""
    try:
        if not isinstance(plain_password, str) or not isinstance(hashed_password, str):
            return False
        if not plain_password:
            return False

        password_bytes = plain_password.encode("utf-8")
        if len(password_bytes) > MAX_PASSWORD_BYTES:
            return False

        return bcrypt.checkpw(password_bytes, hashed_password.encode("ascii"))
    except Exception:
        # Verification is a security boundary: fail closed without leaking internals.
        return False

