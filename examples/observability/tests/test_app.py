from __future__ import annotations

import logging

from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.semconv.attributes import (
    error_attributes,
    http_attributes,
    url_attributes,
    user_agent_attributes,
)
from opentelemetry.trace import SpanKind, StatusCode

from obs.app import Request
from obs.logs import REDACTED
from obs.telemetry import HTTP_DURATION, MAX_ATTRIBUTE_LENGTH, build
from tests.conftest import TRACE_ID, TRACEPARENT, Harness, make

EXPORT = "/orders/{order_id}/export"
ORDER = "/orders/{order_id}"


def export(
    order_id: str = "42",
    *,
    actor: str | None = "user-7",
    tenant: str | None = "t-1",
    headers: dict[str, str] | None = None,
) -> Request:
    return Request(
        method="POST",
        target=f"/orders/{order_id}/export",
        route=EXPORT,
        params={"order_id": order_id},
        actor=actor,
        tenant=tenant,
        headers=headers or {},
    )


def view(order_id: str, target: str | None = None) -> Request:
    return Request(
        method="GET",
        target=target or f"/orders/{order_id}",
        route=ORDER,
        params={"order_id": order_id},
    )


def server_span(harness: Harness) -> ReadableSpan:
    [span] = [s for s in harness.telemetry.finished_spans() if s.kind is SpanKind.SERVER]
    return span


def test_server_span_follows_http_semantic_conventions(harness: Harness) -> None:
    response = harness.app.handle(view("42", "/orders/42?expand=items"))
    assert response.status == 200
    span = server_span(harness)
    assert span.name == "GET /orders/{order_id}"
    assert span.attributes is not None
    assert dict(span.attributes) == {
        http_attributes.HTTP_REQUEST_METHOD: "GET",
        http_attributes.HTTP_ROUTE: ORDER,
        http_attributes.HTTP_RESPONSE_STATUS_CODE: 200,
        url_attributes.URL_PATH: f"/orders/42?expand={REDACTED}",
        url_attributes.URL_SCHEME: "https",
    }
    assert span.status.status_code is StatusCode.UNSET
    assert span.resource.attributes["service.name"] == "orders"


def test_client_errors_do_not_mark_the_server_span_as_failed(harness: Harness) -> None:
    unauthenticated = harness.app.handle(export(actor=None))
    missing = harness.app.handle(Request(method="GET", target="/nope", route=None))
    assert (unauthenticated.status, missing.status) == (401, 404)
    spans = harness.telemetry.finished_spans()
    assert [span.status.status_code for span in spans] == [StatusCode.UNSET, StatusCode.UNSET]
    assert spans[1].name == "GET"  # no route matched: no raw path in the span name


def test_unhandled_error_returns_a_generic_body_and_logs_once(harness: Harness) -> None:
    response = harness.app.handle(view("broken"))
    assert response == response.__class__(
        500,
        {"error": "internal error", "request_id": "id-1"},
        {"x-request-id": "id-1"},
    )
    span = server_span(harness)
    assert span.status.status_code is StatusCode.ERROR
    assert span.attributes is not None
    assert span.attributes[error_attributes.ERROR_TYPE] == "500"
    assert span.events == ()  # no exception event with an unscrubbed message
    assert "hunter2" not in str(dict(span.attributes))
    [failure] = harness.log.events("request.failed")
    assert (failure["severity"], failure["exception.type"]) == ("ERROR", "RuntimeError")
    assert "hunter2" not in str(harness.log.records)
    assert failure["trace_id"] == format(span.context.trace_id, "032x")


def test_valid_request_ids_are_echoed_and_others_replaced(harness: Harness) -> None:
    good = harness.app.handle(view("1"))
    assert good.headers["x-request-id"] == "id-1"
    echoed = harness.app.handle(
        Request(
            method="GET",
            target="/orders/2",
            route=ORDER,
            params={"order_id": "2"},
            headers={"X-Request-Id": "req-abc.123"},
        )
    )
    assert echoed.headers["x-request-id"] == "req-abc.123"
    for bad in ("a" * 65, "two\nlines", "spaces here", ""):
        response = harness.app.handle(
            Request(
                method="GET",
                target="/orders/3",
                route=ORDER,
                params={"order_id": "3"},
                headers={"x-request-id": bad},
            )
        )
        assert response.headers["x-request-id"].startswith("id-")


def test_export_audits_and_enqueues_a_job_carrying_the_producer_context(
    harness: Harness,
) -> None:
    response = harness.app.handle(export("42"))
    assert response.status == 202
    [job] = harness.app.jobs
    assert job.payload == {"order_id": "42", "tenant": "t-1"}
    assert job.headers["x-request-id"] == response.headers["x-request-id"]
    producer, server = harness.telemetry.finished_spans()
    assert (producer.kind, producer.name) == (SpanKind.PRODUCER, "send exports")
    assert producer.parent is not None
    assert producer.parent.span_id == server.context.span_id
    expected = f"00-{producer.context.trace_id:032x}-{producer.context.span_id:016x}-"
    assert job.headers["traceparent"].startswith(expected)
    [audit] = harness.audit.records
    assert {key: audit[key] for key in ("actor", "tenant", "resource", "outcome", "job_id")} == {
        "actor": "user-7",
        "tenant": "t-1",
        "resource": "order/42",
        "outcome": "success",
        "job_id": job.id,
    }


def test_one_completion_log_line_per_request(harness: Harness) -> None:
    harness.app.handle(view("42"))
    [line] = harness.log.events("request.completed")
    assert {key: line[key] for key in ("route", "status", "duration_s", "request_id")} == {
        "route": ORDER,
        "status": 200,
        "duration_s": 0.05,
        "request_id": "id-1",
    }


def test_health_check_is_minimal_and_untraced(harness: Harness) -> None:
    response = harness.app.handle(Request(method="GET", target="/health", route="/health"))
    assert (response.status, response.body) == (200, {"status": "ok"})
    assert harness.telemetry.finished_spans() == []
    assert harness.log.records == []


def test_request_duration_histogram_has_bounded_attributes(harness: Harness) -> None:
    for order_id in ("1", "2", "3"):
        harness.app.handle(view(order_id))
    harness.app.handle(view("broken"))
    points = {
        tuple(sorted(dict(point.attributes).items())): point
        for point in harness.telemetry.points(HTTP_DURATION)
    }
    ok = (
        (http_attributes.HTTP_REQUEST_METHOD, "GET"),
        (http_attributes.HTTP_RESPONSE_STATUS_CODE, 200),
        (http_attributes.HTTP_ROUTE, ORDER),
    )
    failed = (
        (error_attributes.ERROR_TYPE, "500"),
        (http_attributes.HTTP_REQUEST_METHOD, "GET"),
        (http_attributes.HTTP_RESPONSE_STATUS_CODE, 500),
        (http_attributes.HTTP_ROUTE, ORDER),
    )
    assert set(points) == {ok, failed}  # three order ids, one series
    assert points[ok].count == 3
    assert round(points[ok].sum, 9) == 0.15
    # The boundaries the HTTP semantic conventions recommend for this metric.
    assert list(points[ok].explicit_bounds) == [
        0.005,
        0.01,
        0.025,
        0.05,
        0.075,
        0.1,
        0.25,
        0.5,
        0.75,
        1,
        2.5,
        5,
        7.5,
        10,
    ]


def test_unmatched_paths_do_not_create_new_series(harness: Harness) -> None:
    for n in range(50):
        harness.app.handle(Request(method="GET", target=f"/scan/{n}", route=None))
    [point] = harness.telemetry.points(HTTP_DURATION)
    assert dict(point.attributes) == {
        http_attributes.HTTP_REQUEST_METHOD: "GET",
        http_attributes.HTTP_RESPONSE_STATUS_CODE: 404,
    }
    assert point.count == 50


def test_long_attribute_values_are_truncated(harness: Harness) -> None:
    agent = "x" * 5000
    harness.app.handle(
        Request(
            method="GET",
            target="/orders/1",
            route=ORDER,
            params={"order_id": "1"},
            headers={"User-Agent": agent},
        )
    )
    attributes = server_span(harness).attributes
    assert attributes is not None
    assert attributes[user_agent_attributes.USER_AGENT_ORIGINAL] == "x" * MAX_ATTRIBUTE_LENGTH


def test_untrusted_caller_cannot_choose_our_trace(harness: Harness) -> None:
    harness.app.handle(export(headers={"traceparent": TRACEPARENT}))
    server = harness.telemetry.finished_spans()[-1]
    assert f"{server.context.trace_id:032x}" != TRACE_ID
    assert [f"{link.context.trace_id:032x}" for link in server.links] == [TRACE_ID]


def test_audit_survives_quiet_diagnostics_and_zero_sampling() -> None:
    quiet = build(service="orders", version="1", environment="test", sample_ratio=0.0)
    try:
        harness = make(quiet, diagnostic_level=logging.WARNING)
        harness.app.handle(export("42"))
        assert quiet.finished_spans() == []
        assert harness.log.records == []
        [audit] = harness.audit.records
        assert audit["outcome"] == "success"
        assert len(audit["trace_id"]) == 32  # unsampled traces still have ids for correlation
    finally:
        quiet.shutdown()
