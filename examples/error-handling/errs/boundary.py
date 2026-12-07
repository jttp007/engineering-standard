"""The one place where failures become responses and log records.

Inner layers raise typed errors or wrap causes with ``raise ... from``; they do
not log. The boundary logs each failure once (expected client errors without a
traceback, unexpected ones with it), returns problem details, and catches only
``Exception``: cancellation and interpreter exits are ``BaseException`` and
pass through, so a cancelled request is never reported as a result.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable

from errs.domain import AppError, DeadlineExceeded
from errs.problem import Response, internal_error, problem

log = logging.getLogger("errs.boundary")

JSON = {"Content-Type": "application/json"}


def _leaves(error: BaseException) -> list[BaseException]:
    if isinstance(error, BaseExceptionGroup):
        return [leaf for inner in error.exceptions for leaf in _leaves(inner)]
    return [error]


def _log(error: BaseException, request_id: str) -> None:
    if isinstance(error, AppError):
        level = logging.WARNING if error.status >= 500 else logging.INFO
        log.log(level, "request %s failed: %s %s", request_id, error.code, error.detail)
    else:
        log.error(
            "request %s failed unexpectedly",
            request_id,
            exc_info=(type(error), error, error.__traceback__),
        )


def _most_relevant(errors: list[BaseException]) -> BaseException:
    """An unexpected defect outranks every expected error; otherwise the highest status."""
    for error in errors:
        if not isinstance(error, AppError):
            return error
    return max(errors, key=lambda e: e.status if isinstance(e, AppError) else 0)


def respond_to(error: Exception, *, request_id: str, instance: str) -> Response:
    leaves = _leaves(error)
    for leaf in leaves:
        _log(leaf, request_id)
    chosen = _most_relevant(leaves)
    if isinstance(chosen, AppError):
        return problem(chosen, request_id=request_id, instance=instance)
    return internal_error(request_id=request_id, instance=instance)


def handle(
    operation: Callable[[], dict[str, object]], *, request_id: str, instance: str
) -> Response:
    try:
        body = operation()
    except Exception as error:  # not BaseException: cancellation and exits propagate
        return respond_to(error, request_id=request_id, instance=instance)
    return Response(200, body, dict(JSON))


async def handle_async(
    operation: Callable[[], Awaitable[dict[str, object]]],
    *,
    request_id: str,
    instance: str,
    timeout: float,
) -> Response:
    timer = asyncio.timeout(timeout)
    try:
        async with timer:
            body = await operation()
    except TimeoutError as error:
        if timer.expired():  # our deadline, not a timeout inside a dependency adapter
            expired = DeadlineExceeded("The request did not finish in time.")
            return respond_to(expired, request_id=request_id, instance=instance)
        return respond_to(error, request_id=request_id, instance=instance)
    except Exception as error:
        return respond_to(error, request_id=request_id, instance=instance)
    return Response(200, body, dict(JSON))
