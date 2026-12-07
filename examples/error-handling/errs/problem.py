"""Translate errors into RFC 9457 problem details at the HTTP boundary.

Expected errors keep their stable code, type URI, title, and safe detail.
Unexpected errors become one generic 500 response: the exception text, its
type, and its traceback stay in the server's logs.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from errs.domain import (
    AppError,
    DependencyUnavailable,
    RateLimited,
    Unauthenticated,
    ValidationFailed,
)

PROBLEM_TYPES = "https://errors.example.com/problems/"
MEDIA_TYPE = "application/problem+json"
GENERIC_DETAIL = "An unexpected error occurred. Quote the request ID if you contact support."


@dataclass(frozen=True, slots=True)
class Response:
    status: int
    body: dict[str, object]
    headers: dict[str, str] = field(default_factory=dict)


def type_uri(code: str) -> str:
    return PROBLEM_TYPES + code.lower().replace("_", "-")


def _headers() -> dict[str, str]:
    return {"Content-Type": MEDIA_TYPE, "Cache-Control": "no-store"}


def problem(error: AppError, *, request_id: str, instance: str) -> Response:
    body: dict[str, object] = {
        "type": type_uri(error.code),
        "title": error.title,
        "status": error.status,
        "detail": error.detail,
        "instance": instance,
        "code": error.code,
        "request_id": request_id,
    }
    if isinstance(error, ValidationFailed):
        body["errors"] = [{"pointer": e.pointer, "detail": e.detail} for e in error.errors]
    if error.meta:
        body["meta"] = dict(error.meta)
    headers = _headers()
    if isinstance(error, RateLimited | DependencyUnavailable):
        headers["Retry-After"] = str(error.retry_after)
    if isinstance(error, Unauthenticated):
        headers["WWW-Authenticate"] = "Bearer"
    return Response(error.status, body, headers)


def internal_error(*, request_id: str, instance: str) -> Response:
    body: dict[str, object] = {
        "type": "about:blank",
        "title": "Internal Server Error",
        "status": 500,
        "detail": GENERIC_DETAIL,
        "instance": instance,
        "request_id": request_id,
    }
    return Response(500, body, _headers())
