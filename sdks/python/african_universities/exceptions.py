from __future__ import annotations


class AfricanUniversitiesError(Exception):
    """Base exception raised for African Universities API client errors."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class AuthenticationError(AfricanUniversitiesError):
    """Raised on HTTP 401 or 403 responses without exposing credentials."""


class NotFoundError(AfricanUniversitiesError):
    """Raised when a requested institution, country, or route returns HTTP 404."""


class ValidationError(AfricanUniversitiesError):
    """Raised when the API rejects request parameters or payload with HTTP 400 or 422."""


class RateLimitError(AfricanUniversitiesError):
    """Raised when the API returns HTTP 429 Too Many Requests."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = 429,
        retry_after: int | None = None,
    ) -> None:
        super().__init__(message, status_code=status_code)
        self.retry_after = retry_after
