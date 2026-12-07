from __future__ import annotations

import logging

import pytest

from obs import logs
from obs.logs import REDACTED
from obs.telemetry import Telemetry
from tests.conftest import capture


def test_records_share_stable_fields_and_carry_the_trace(telemetry: Telemetry) -> None:
    logger, handler = capture("logs")
    logs.event(logger, logging.INFO, "order.viewed", "viewed", order_id="o-1")
    with telemetry.tracer.start_as_current_span("GET /orders/{order_id}") as span:
        logs.event(logger, logging.WARNING, "order.slow", "slow", order_id="o-1")
        context = span.get_span_context()
    outside, inside = handler.records
    assert set(outside) == {
        "timestamp",
        "severity",
        "logger",
        "service.name",
        "deployment.environment.name",
        "event.name",
        "message",
        "order_id",
    }
    assert outside["timestamp"].endswith("+00:00")
    assert (outside["severity"], outside["event.name"]) == ("INFO", "order.viewed")
    assert inside["trace_id"] == format(context.trace_id, "032x")
    assert inside["span_id"] == format(context.span_id, "016x")
    assert int(inside["trace_flags"], 16) & 0x01  # sampled


def test_event_fields_cannot_overwrite_reserved_fields() -> None:
    logger, handler = capture("logs")
    logs.event(logger, logging.INFO, "x", "real", severity="DEBUG", message="fake", trace_id="1")
    [record] = handler.records
    assert (record["severity"], record["message"]) == ("INFO", "real")
    assert "trace_id" not in record


def test_sensitive_keys_are_redacted_at_any_depth() -> None:
    scrubbed = logs.scrub(
        {
            "Authorization": "Bearer abc",
            "headers": {"Cookie": "sid=1", "accept": "json"},
            "items": [{"card_number": "4111111111111111", "qty": 2}],
            "password": None,
        }
    )
    assert scrubbed == {
        "Authorization": REDACTED,
        "headers": {"Cookie": REDACTED, "accept": "json"},
        "items": [{"card_number": REDACTED, "qty": 2}],
        "password": REDACTED,
    }


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("auth: Bearer eyJhbGciOi.payload.sig", f"auth: Bearer {REDACTED}"),
        ("retry with password=hunter2 now", f"retry with password={REDACTED} now"),
        ("GET /cb?token=abc&state=x", f"GET /cb?token={REDACTED}&state=x"),
        (
            "dsn postgres://app:s3cret@db:5432/orders",
            f"dsn postgres://app:{REDACTED}@db:5432/orders",
        ),
        ("nothing secret here", "nothing secret here"),
    ],
)
def test_secrets_are_removed_from_text(text: str, expected: str) -> None:
    assert logs.scrub_text(text) == expected


@pytest.mark.parametrize(
    ("target", "expected"),
    [
        ("/search?q=alice@example.com&page=2", f"/search?q={REDACTED}&page={REDACTED}"),
        ("/orders/42", "/orders/42"),
        ("/cb?flag", f"/cb?flag={REDACTED}"),
    ],
)
def test_query_values_never_reach_logs_or_spans(target: str, expected: str) -> None:
    assert logs.safe_target(target) == expected


def test_exceptions_are_logged_with_type_and_a_scrubbed_trace() -> None:
    logger, handler = capture("logs")
    try:
        raise ConnectionError("connect to postgres://app:pw@db failed, password=pw")
    except ConnectionError:
        logger.exception("db down", extra={"event": "db.down"})
    [record] = handler.records
    assert record["exception.type"] == "ConnectionError"
    assert "password=pw" not in record["exception.message"]
    assert "password=pw" not in record["exception.stacktrace"]
    assert "Traceback" in record["exception.stacktrace"]


def test_audit_events_carry_who_what_and_outcome() -> None:
    logger, handler = capture("audit")
    logs.audit(
        logger,
        actor="user-7",
        action="order.export.requested",
        resource="order/42",
        tenant="t-1",
        outcome="success",
    )
    [record] = handler.records
    assert {key: record[key] for key in ("event.name", "actor", "action", "outcome")} == {
        "event.name": "audit",
        "actor": "user-7",
        "action": "order.export.requested",
        "outcome": "success",
    }


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"outcome": "ok"}, "outcome must be one of"),
        ({"actor": ""}, "needs actor"),
        ({"action": ""}, "needs action"),
        ({"resource": ""}, "needs resource"),
    ],
)
def test_incomplete_audit_events_are_rejected(change: dict[str, str], message: str) -> None:
    logger, handler = capture("audit")
    fields = {
        "actor": "user-7",
        "action": "order.export.requested",
        "resource": "order/42",
        "tenant": "t-1",
        "outcome": "success",
    } | change
    with pytest.raises(ValueError, match=message):
        logs.audit(logger, **fields)
    assert handler.records == []
