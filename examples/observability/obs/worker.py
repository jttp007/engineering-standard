"""Process a job in its own CONSUMER span, linked to the request that created it.

The job runs later, maybe much later, so it starts a new trace instead of extending
the request's trace with a long gap; a span link points back to the PRODUCER span
whose context the job carries. The request id travels with the job, so the logs of
the request and of the job can be found with one search.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from opentelemetry.context import Context
from opentelemetry.semconv.attributes import error_attributes
from opentelemetry.trace import Link, SpanKind, Status, StatusCode

from obs import logs, propagation
from obs.app import Job
from obs.telemetry import JOB_DURATION, Telemetry


class Worker:
    def __init__(
        self, telemetry: Telemetry, *, clock: Callable[[], float], log: logging.Logger
    ) -> None:
        self._tracer = telemetry.tracer
        self._duration = telemetry.meter.create_histogram(
            JOB_DURATION, unit="s", description="Duration of processing one job."
        )
        self._clock = clock
        self._log = log

    def process(self, job: Job, handler: Callable[[Job], None]) -> str:
        creation = propagation.remote_span_context(job.headers)
        links = (Link(creation),) if creation.is_valid else ()
        start = self._clock()
        request_id = job.headers.get("x-request-id")
        with self._tracer.start_as_current_span(
            f"process {job.queue}",
            context=Context(),
            kind=SpanKind.CONSUMER,
            links=links,
            attributes={
                "messaging.operation.name": "process",
                "messaging.destination.name": job.queue,
                "messaging.message.id": job.id,
            },
            record_exception=False,
            set_status_on_exception=False,
        ) as span:
            metric_attributes = {
                "messaging.operation.name": "process",
                "messaging.destination.name": job.queue,
            }
            try:
                handler(job)
                outcome = "success"
            except Exception as error:
                outcome = "failure"
                error_type = type(error).__qualname__
                span.set_status(Status(StatusCode.ERROR))
                span.set_attribute(error_attributes.ERROR_TYPE, error_type)
                metric_attributes[error_attributes.ERROR_TYPE] = error_type
                self._log.error(
                    "job failed",
                    exc_info=error,
                    extra={
                        "event": "job.failed",
                        "fields": {"job_id": job.id, "request_id": request_id},
                    },
                )
            elapsed = self._clock() - start
            self._duration.record(elapsed, metric_attributes)
            logs.event(
                self._log,
                logging.INFO,
                "job.completed",
                f"process {job.queue} {outcome}",
                job_id=job.id,
                queue=job.queue,
                request_id=request_id,
                outcome=outcome,
                queue_wait_s=round(start - job.enqueued_at, 6),
                duration_s=round(elapsed, 6),
            )
        return outcome
