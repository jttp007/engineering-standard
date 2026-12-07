"""Typed errors for expected outcomes, each with a stable code and a safe message.

The code (with the type URI derived from it) is the contract clients may rely
on; the safe detail is written for the client and never contains internal
details. Anything that is not an ``AppError`` is an unexpected defect.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass


class AppError(Exception):
    code = "APP_ERROR"
    status = 500
    title = "Application error"
    retryable = False

    def __init__(self, detail: str, *, meta: Mapping[str, str] | None = None) -> None:
        super().__init__(detail)
        self.detail = detail
        self.meta = dict(meta or {})


@dataclass(frozen=True, slots=True)
class FieldError:
    pointer: str  # a JSON Pointer into the request body, for example "/email"
    detail: str


class ValidationFailed(AppError):
    code = "VALIDATION_FAILED"
    status = 422
    title = "The request has invalid fields"

    def __init__(self, errors: list[FieldError]) -> None:
        if not errors:
            raise ValueError("a validation failure needs at least one field error")
        super().__init__("One or more fields are invalid.")
        self.errors = list(errors)


class Unauthenticated(AppError):
    code = "UNAUTHENTICATED"
    status = 401
    title = "Authentication required"


class Forbidden(AppError):
    code = "FORBIDDEN"
    status = 403
    title = "Not allowed"


class NotFound(AppError):
    code = "NOT_FOUND"
    status = 404
    title = "Not found"


class Conflict(AppError):
    code = "CONFLICT"
    status = 409
    title = "Conflict with the current state"


class RateLimited(AppError):
    code = "RATE_LIMITED"
    status = 429
    title = "Too many requests"
    retryable = True

    def __init__(self, detail: str, *, retry_after: int) -> None:
        super().__init__(detail)
        self.retry_after = retry_after


class DependencyUnavailable(AppError):
    code = "DEPENDENCY_UNAVAILABLE"
    status = 503
    title = "Temporarily unavailable"
    retryable = True

    def __init__(self, detail: str, *, retry_after: int = 1) -> None:
        super().__init__(detail)
        self.retry_after = retry_after


class DeadlineExceeded(AppError):
    code = "DEADLINE_EXCEEDED"
    status = 504
    title = "The request took too long"
    retryable = True


def is_retryable(error: BaseException) -> bool:
    """Only transient, declared-retryable failures are retried; defects never are."""
    return isinstance(error, AppError) and error.retryable
