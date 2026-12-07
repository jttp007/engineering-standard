from __future__ import annotations

from opentelemetry.semconv.attributes import error_attributes
from opentelemetry.trace import SpanKind, StatusCode

from obs.app import Job, Request
from obs.telemetry import JOB_DURATION
from tests.conftest import Harness


def enqueue(harness: Harness) -> Job:
    harness.app.handle(
        Request(
            method="POST",
            target="/orders/42/export",
            route="/orders/{order_id}/export",
            params={"order_id": "42"},
            actor="user-7",
            tenant="t-1",
        )
    )
    [job] = harness.app.jobs
    return job


def ok(job: Job) -> None:
    pass


def failing(job: Job) -> None:
    raise TimeoutError("storage did not answer")


def test_job_runs_in_a_new_trace_linked_to_its_producer(harness: Harness) -> None:
    job = enqueue(harness)
    assert harness.worker.process(job, ok) == "success"
    producer, server, consumer = harness.telemetry.finished_spans()
    assert (consumer.kind, consumer.name) == (SpanKind.CONSUMER, "process exports")
    assert consumer.parent is None
    assert consumer.context.trace_id != server.context.trace_id
    [link] = consumer.links
    assert (link.context.trace_id, link.context.span_id) == (
        producer.context.trace_id,
        producer.context.span_id,
    )
    assert consumer.attributes is not None
    assert dict(consumer.attributes) == {
        "messaging.operation.name": "process",
        "messaging.destination.name": "exports",
        "messaging.message.id": job.id,
    }


def test_request_and_job_logs_share_the_request_id(harness: Harness) -> None:
    job = enqueue(harness)
    harness.worker.process(job, ok)
    [request_line] = harness.log.events("request.completed")
    [job_line] = harness.worker_log.events("job.completed")
    assert job_line["request_id"] == request_line["request_id"]
    assert job_line["trace_id"] != request_line["trace_id"]
    assert job_line["queue_wait_s"] == 0.1  # enqueued mid-request, picked up after it
    assert job_line["outcome"] == "success"


def test_failed_job_marks_its_span_and_metric_with_the_error_type(harness: Harness) -> None:
    job = enqueue(harness)
    assert harness.worker.process(job, failing) == "failure"
    consumer = harness.telemetry.finished_spans()[-1]
    assert consumer.status.status_code is StatusCode.ERROR
    assert consumer.attributes is not None
    assert consumer.attributes[error_attributes.ERROR_TYPE] == "TimeoutError"
    [failure] = harness.worker_log.events("job.failed")
    assert (failure["severity"], failure["exception.type"]) == ("ERROR", "TimeoutError")
    [point] = harness.telemetry.points(JOB_DURATION)
    assert dict(point.attributes)[error_attributes.ERROR_TYPE] == "TimeoutError"


def test_job_metric_leaves_out_the_message_id(harness: Harness) -> None:
    for _ in range(3):
        harness.app.jobs.clear()
        harness.worker.process(enqueue(harness), ok)
    [point] = harness.telemetry.points(JOB_DURATION)
    assert dict(point.attributes) == {
        "messaging.operation.name": "process",
        "messaging.destination.name": "exports",
    }
    assert point.count == 3


def test_job_without_or_with_broken_trace_headers_still_runs(harness: Harness) -> None:
    for headers in ({}, {"traceparent": "00-zz-zz-01"}):
        job = Job(id="j1", queue="exports", payload={}, headers=headers, enqueued_at=0.0)
        assert harness.worker.process(job, ok) == "success"
    assert [span.links for span in harness.telemetry.finished_spans()] == [(), ()]
