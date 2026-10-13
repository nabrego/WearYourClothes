from fastapi import HTTPException, status
from starlette.status import (
    HTTP_401_UNAUTHORIZED,
    HTTP_403_FORBIDDEN,
    HTTP_500_INTERNAL_SERVER_ERROR,
)


class InvalidGoogleIdentity(ValueError):
    """Verified Google claims are missing required account information."""

class AccountConflictError(Exception):
    """The email is already associated with a different local account."""

class LogoutError(Exception):
    """The login session could not be revoked."""

class NotAuthenticated(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated"
        )

class UntrustedRequestOrigin(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Untrusted request origin"
        )

class InvalidCSRFToken(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=HTTP_403_FORBIDDEN,
            detail="Invalid CSRF token"
        )

class GoogleAuthenticationFailed(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=HTTP_401_UNAUTHORIZED,
            detail="Google authentication failed",
        )

class UnableToLogout(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            status_code=HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to logout. Please try again.",
        )
