import re

import pytest

from errs.domain import (
    AppError,
    Conflict,
    DeadlineExceeded,
    DependencyUnavailable,
    FieldError,
    Forbidden,
    NotFound,
    RateLimited,
    Unauthenticated,
    ValidationFailed,
    is_retryable,
)
from errs.problem import GENERIC_DETAIL, MEDIA_TYPE, internal_error, problem, type_uri

IDS = {"request_id": "req-7", "instance": "/orders/42"}


def test_validation_failures_list_each_field_with_a_json_pointer() -> None:
    error = ValidationFailed(
        [FieldError("/email", "Must be an e-mail address."), FieldError("/qty", "Must be 1-99.")]
    )
    response = problem(error, **IDS)
    assert response.status == 422
    assert response.body == {
        "type": "https://errors.example.com/problems/validation-failed",
        "title": "The request has invalid fields",
        "status": 422,
        "detail": "One or more fields are invalid.",
        "instance": "/orders/42",
        "code": "VALIDATION_FAILED",
        "request_id": "req-7",
        "errors": [
            {"pointer": "/email", "detail": "Must be an e-mail address."},
            {"pointer": "/qty", "detail": "Must be 1-99."},
        ],
    }
    assert response.headers == {"Content-Type": MEDIA_TYPE, "Cache-Control": "no-store"}


def test_a_validation_failure_needs_a_field() -> None:
    with pytest.raises(ValueError, match="at least one field"):
        ValidationFailed([])


@pytest.mark.parametrize(
    ("error", "status", "extra_headers"),
    [
        (Unauthenticated("Sign in first."), 401, {"WWW-Authenticate": "Bearer"}),
        (Forbidden("No."), 403, {}),
        (NotFound("No such order."), 404, {}),
        (Conflict("Order already paid."), 409, {}),
        (RateLimited("Slow down.", retry_after=30), 429, {"Retry-After": "30"}),
        (DependencyUnavailable("Try again.", retry_after=5), 503, {"Retry-After": "5"}),
        (DeadlineExceeded("Too slow."), 504, {}),
    ],
)
def test_each_expected_error_has_its_status_type_and_headers(
    error: AppError, status: int, extra_headers: dict[str, str]
) -> None:
    response = problem(error, **IDS)
    assert response.status == status
    assert response.body["status"] == status
    assert response.body["type"] == type_uri(error.code)
    assert response.body["detail"] == error.detail
    assert {
        k: v for k, v in response.headers.items() if k not in ("Content-Type", "Cache-Control")
    } == (extra_headers)


def test_codes_are_unique_and_stable_identifiers() -> None:
    classes: list[type[AppError]] = [
        ValidationFailed,
        Unauthenticated,
        Forbidden,
        NotFound,
        Conflict,
        RateLimited,
        DependencyUnavailable,
        DeadlineExceeded,
    ]
    codes = [cls.code for cls in classes]
    assert len(set(codes)) == len(codes)
    assert all(re.fullmatch(r"[A-Z][A-Z_]{0,62}", code) for code in codes)
    assert type_uri("DEPENDENCY_UNAVAILABLE").endswith("/dependency-unavailable")


def test_request_specific_values_go_in_metadata_not_only_in_text() -> None:
    error = Conflict("Order 42 is already paid.", meta={"order_id": "42"})
    assert problem(error, **IDS).body["meta"] == {"order_id": "42"}
    assert "meta" not in problem(Conflict("Already paid."), **IDS).body


def test_unexpected_errors_get_a_generic_response() -> None:
    response = internal_error(**IDS)
    assert response.status == 500
    assert response.body == {
        "type": "about:blank",
        "title": "Internal Server Error",
        "status": 500,
        "detail": GENERIC_DETAIL,
        "instance": "/orders/42",
        "request_id": "req-7",
    }
    assert response.headers["Content-Type"] == MEDIA_TYPE


@pytest.mark.parametrize(
    ("error", "retry"),
    [
        (DependencyUnavailable("down"), True),
        (RateLimited("slow", retry_after=1), True),
        (DeadlineExceeded("late"), True),
        (ValidationFailed([FieldError("/a", "bad")]), False),
        (NotFound("gone"), False),
        (Conflict("taken"), False),
        (RuntimeError("bug"), False),  # defects are not retried: they fail the same way again
    ],
)
def test_only_transient_errors_are_retryable(error: BaseException, retry: bool) -> None:
    assert is_retryable(error) is retry
