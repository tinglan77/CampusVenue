class SecurityError(Exception):
    """Base class for non-HTTP authentication and security errors."""


class PasswordSecurityError(SecurityError):
    """Base class for password processing failures."""


class PasswordValidationError(PasswordSecurityError):
    """The supplied password cannot be processed safely."""


class PasswordLengthError(PasswordValidationError):
    """The password exceeds bcrypt's UTF-8 byte limit."""


class PasswordHashingError(PasswordSecurityError):
    """The password hashing backend failed without exposing internal details."""


class TokenError(SecurityError):
    """Base class for JWT processing and validation errors."""


class InvalidTokenError(TokenError):
    """The token is malformed or otherwise invalid."""


class ExpiredTokenError(InvalidTokenError):
    """The token's expiration time has passed."""


class MissingTokenClaimError(InvalidTokenError):
    """A required JWT claim is absent."""


class InvalidTokenClaimError(InvalidTokenError):
    """A JWT claim is present but does not meet the application's rules."""


class InvalidTokenSignatureError(InvalidTokenError):
    """The token signature does not match its signed content."""


class TokenConfigurationError(TokenError):
    """The application attempted to use an unsupported token algorithm."""

