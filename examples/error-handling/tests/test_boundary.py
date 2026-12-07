import asyncio
import json
import logging
import sys
import warnings
from collections.abc import Awaitable, Callable, Coroutine
from typing import Any

import pytest

from errs.boundary import handle, handle_async, respond_to
from errs.domain import Conflict, DependencyUnavailable, NotFound
from errs.problem import GENERIC_DETAIL, Response, internal_error
from errs.redact import RedactingFilter

IDS = {"request_id": "req-9", "instance": "/orders/42"}


@pytest.fixture
def logs(caplog: pytest.LogCaptureFixture) -> pytest.LogCaptureFixture:
    caplog.handler.addFilter(RedactingFilter())
    caplog.set_level(logging.INFO, logger="errs")
    return caplog


def load_order() -> dict[str, object]:
    try:
        raise ConnectionError("db at postgresql://app:s3cr3t@db/shop refused")
    except ConnectionError as error:
        # An inner layer adds context and keeps the cause, but does not log.
        raise RuntimeError("loading order 42 failed") from error


def test_success_returns_the_body() -> None:
    response = handle(lambda: {"id": 42}, **IDS)
    assert response == Response(200, {"id": 42}, {"Content-Type": "application/json"})


def test_unexpected_errors_reveal_nothing_to_the_client(logs: pytest.LogCaptureFixture) -> None:
    response = handle(load_order, **IDS)
    assert response == internal_error(**IDS)
    sent = json.dumps(response.body)
    for leaked in ("s3cr3t", "postgresql", "RuntimeError", "loading order", "Traceback"):
        assert leaked not in sent
    assert response.body["detail"] == GENERIC_DETAIL


def test_unexpected_errors_are_logged_once_with_the_cause_and_no_secrets(
    logs: pytest.LogCaptureFixture,
) -> None:
    handle(load_order, **IDS)
    assert [(r.levelname, r.getMessage()) for r in logs.records] == [
        ("ERROR", "request req-9 failed unexpectedly")
    ]
    assert "ConnectionError" in logs.text  # the cause chain is kept for diagnosis
    assert "The above exception was the direct cause" in logs.text
    assert "s3cr3t" not in logs.text


def test_expected_errors_are_logged_once_without_a_traceback(
    logs: pytest.LogCaptureFixture,
) -> None:
    def missing() -> dict[str, object]:
        raise NotFound("No such order.")

    def down() -> dict[str, object]:
        raise DependencyUnavailable("Payments are unavailable.", retry_after=3)

    assert handle(missing, **IDS).status == 404
    assert handle(down, **IDS).headers["Retry-After"] == "3"
    assert [(r.levelname, r.exc_info) for r in logs.records] == [("INFO", None), ("WARNING", None)]


def test_interrupts_are_not_turned_into_responses() -> None:
    def interrupted() -> dict[str, object]:
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        handle(interrupted, **IDS)


def run[T](coroutine: Awaitable[T]) -> T:
    async def main() -> T:
        return await coroutine

    return asyncio.run(main())


def two_calls(
    first: Callable[[], Coroutine[Any, Any, None]], second: Callable[[], Coroutine[Any, Any, None]]
) -> Callable[[], Awaitable[dict[str, object]]]:
    async def operation() -> dict[str, object]:
        async with asyncio.TaskGroup() as group:
            group.create_task(first())
            group.create_task(second())
        return {}

    return operation


def failing(error: Exception) -> Callable[[], Coroutine[Any, Any, None]]:
    async def call() -> None:
        raise error

    return call


def test_a_defect_in_concurrent_work_outranks_expected_errors(
    logs: pytest.LogCaptureFixture,
) -> None:
    operation = two_calls(failing(NotFound("gone")), failing(KeyError("bug")))
    response = run(handle_async(operation, timeout=5, **IDS))
    assert response.status == 500
    assert sorted(r.levelname for r in logs.records) == ["ERROR", "INFO"]  # each failure once


def test_concurrent_expected_errors_report_the_most_severe() -> None:
    down = DependencyUnavailable("Inventory is unavailable.", retry_after=2)
    response = run(
        handle_async(two_calls(failing(Conflict("taken")), failing(down)), timeout=5, **IDS)
    )
    assert response.status == 503
    assert response.headers["Retry-After"] == "2"


def test_nested_groups_are_flattened() -> None:
    nested = ExceptionGroup("outer", [ExceptionGroup("inner", [Conflict("taken")]), NotFound("x")])
    assert respond_to(nested, **IDS).status == 409


def test_our_deadline_becomes_a_504() -> None:
    async def slow() -> dict[str, object]:
        await asyncio.sleep(10)
        return {}

    response = run(handle_async(slow, timeout=0.01, **IDS))
    assert response.status == 504
    assert response.body["code"] == "DEADLINE_EXCEEDED"


def test_a_raw_timeout_inside_a_dependency_is_a_defect_not_our_deadline() -> None:
    async def adapter_without_translation() -> dict[str, object]:
        raise TimeoutError("socket read timed out")

    assert run(handle_async(adapter_without_translation, timeout=5, **IDS)).status == 500


async def cancel_while_running(
    handler: Callable[[], Coroutine[Any, Any, Response]],
) -> asyncio.Task[Response]:
    task = asyncio.create_task(handler())
    await asyncio.sleep(0.01)
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    return task


async def never_finishes() -> dict[str, object]:
    await asyncio.sleep(10)
    return {}


def test_cancellation_propagates_and_is_not_logged_as_a_failure(
    logs: pytest.LogCaptureFixture,
) -> None:
    task = run(cancel_while_running(lambda: handle_async(never_finishes, timeout=5, **IDS)))
    assert task.cancelled()
    assert logs.records == []


def test_catching_base_exception_swallows_cancellation() -> None:
    async def swallowing_handler() -> Response:
        try:
            await never_finishes()
        except BaseException:  # the defect: cancellation becomes an ordinary error response
            return internal_error(**IDS)
        return Response(200, {})

    task = run(cancel_while_running(swallowing_handler))
    assert not task.cancelled()
    assert task.result().status == 500


def test_return_in_finally_silently_discards_the_error() -> None:
    source = (
        "def save():\n"
        "    try:\n"
        "        raise OSError('disk full')\n"
        "    finally:\n"
        "        return 'saved'\n"
    )
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        code = compile(source, "<example>", "exec")
    namespace: dict[str, object] = {}
    exec(code, namespace)  # noqa: S102 - fixed source written above
    save = namespace["save"]
    assert callable(save)
    assert save() == "saved"  # the OSError is lost
    warned = any(issubclass(w.category, SyntaxWarning) for w in caught)
    assert warned is (sys.version_info >= (3, 14))  # PEP 765 warns from Python 3.14
