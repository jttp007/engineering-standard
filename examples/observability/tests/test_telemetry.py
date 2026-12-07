from __future__ import annotations

from collections.abc import Sequence

from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.sdk.trace.export import SpanExporter, SpanExportResult

from obs.app import Request
from obs.telemetry import HTTP_DURATION, JOB_DURATION, OVERFLOW, Telemetry, build
from tests.conftest import make


class BrokenExporter(SpanExporter):
    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        raise ConnectionError("collector unreachable")


def test_metric_views_drop_attributes_outside_the_allow_list(telemetry: Telemetry) -> None:
    histogram = telemetry.meter.create_histogram(HTTP_DURATION, unit="s")
    histogram.record(
        0.2,
        {
            "http.request.method": "GET",
            "http.route": "/orders/{order_id}",
            "user.id": "u-123",
            "url.path": "/orders/42",
        },
    )
    [point] = telemetry.points(HTTP_DURATION)
    assert dict(point.attributes) == {
        "http.request.method": "GET",
        "http.route": "/orders/{order_id}",
    }


def test_cardinality_limit_folds_extra_series_into_one_overflow_point() -> None:
    limited = build(service="orders", version="1", environment="test", cardinality_limit=5)
    try:
        histogram = limited.meter.create_histogram(JOB_DURATION, unit="s")
        for n in range(20):  # a bug: a raw id used as the destination name
            histogram.record(0.1, {"messaging.destination.name": f"tenant-{n}"})
        points = limited.points(JOB_DURATION)
        overflow = [point for point in points if dict(point.attributes) == {OVERFLOW: True}]
        assert len(points) == 6  # five real series plus the overflow point
        assert [point.count for point in overflow] == [15]
        assert sum(point.count for point in points) == 20  # totals stay correct
    finally:
        limited.shutdown()


def test_a_failing_exporter_does_not_fail_the_request() -> None:
    telemetry = build(
        service="orders", version="1", environment="test", extra_exporter=BrokenExporter()
    )
    try:
        harness = make(telemetry)
        response = harness.app.handle(
            Request(
                method="GET",
                target="/orders/1",
                route="/orders/{order_id}",
                params={"order_id": "1"},
            )
        )
        assert response.status == 200
        assert len(telemetry.finished_spans()) == 1  # the healthy exporter still got it
    finally:
        telemetry.shutdown()


def test_resource_identifies_service_version_and_environment(telemetry: Telemetry) -> None:
    with telemetry.tracer.start_as_current_span("x"):
        pass
    [span] = telemetry.finished_spans()
    attributes = dict(span.resource.attributes)
    assert {key: attributes[key] for key in ("service.name", "service.version")} == {
        "service.name": "orders",
        "service.version": "1.4.2",
    }
    assert attributes["deployment.environment.name"] == "test"
