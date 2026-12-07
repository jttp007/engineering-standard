"""A small request handler instrumented the way the standard describes.

One SERVER span per request named ``{method} {route}``, HTTP semantic-convention
attributes, ERROR status only for 5xx, a duration histogram with bounded attributes,
one structured log line per request, an audit event for the state-changing action,
and a PRODUCER span whose context travels with the job it enqueues.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from opentelemetry.semconv.attributes import (
    error_attributes,
    http_attributes,
    url_attributes,
    user_agent_attributes,
)
from opentelemetry.trace import SpanKind, Status, StatusCode

from obs import logs, propagation
from obs.telemetry import HTTP_DURATION, Telemetry

REQUEST_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")
EXPORT_QUEUE = "exports"


@dataclass(frozen=True)
class Request:
    method: str
    target: str  # the path as received, possibly with ids and a query string
    route: str | None  # the matched template, or None when no route matched
    headers: Mapping[str, str] = field(default_factory=dict)
    trusted_caller: bool = False
    actor: str | None = None
    tenant: str | None = None
    params: Mapping[str, str] = field(default_factory=dict)


@dataclass
class Response:
    status: int
    body: dict[str, Any]
    headers: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Job:
    id: str
    queue: str
    payload: dict[str, Any]
    headers: dict[str, str]
    enqueued_at: float


class App:
    def __init__(
        self,
        telemetry: Telemetry,
        *,
        clock: Callable[[], float],
        new_id: Callable[[], str],
        log: logging.Logger,
        audit_log: logging.Logger,
    ) -> None:
        self._tracer = telemetry.tracer
        self._duration = telemetry.meter.create_histogram(
            HTTP_DURATION, unit="s", description="Duration of HTTP server requests."
        )
        self._clock = clock
        self._new_id = new_id
        self._log = log
        self._audit = audit_log
        self.jobs: list[Job] = []

    def handle(self, request: Request) -> Response:
        if request.route == "/health":
            # Liveness only: no dependency detail, no span per probe.
            return Response(200, {"status": "ok"})
        incoming = {name.lower(): value for name, value in request.headers.items()}
        request_id = incoming.get("x-request-id", "")
        if not REQUEST_ID.fullmatch(request_id):
            request_id = self._new_id()
        inbound = propagation.inbound(request.headers, trusted=request.trusted_caller)
        start = self._clock()
        attributes: dict[str, str | int] = {
            http_attributes.HTTP_REQUEST_METHOD: request.method,
            url_attributes.URL_PATH: logs.safe_target(request.target),
            url_attributes.URL_SCHEME: "https",
        }
        if request.route is not None:
            attributes[http_attributes.HTTP_ROUTE] = request.route
        if "user-agent" in incoming:
            attributes[user_agent_attributes.USER_AGENT_ORIGINAL] = incoming["user-agent"]
        name = f"{request.method} {request.route}" if request.route else request.method
        with self._tracer.start_as_current_span(
            name,
            context=inbound.context,
            kind=SpanKind.SERVER,
            links=inbound.links,
            attributes=attributes,
            record_exception=False,
            set_status_on_exception=False,
        ) as span:
            try:
                response = self._dispatch(request, request_id)
            except Exception as error:
                # Logged once, here, with the cause; the client gets a generic body.
                self._log.error(
                    "unhandled error",
                    exc_info=error,
                    extra={"event": "request.failed", "fields": {"request_id": request_id}},
                )
                response = Response(500, {"error": "internal error", "request_id": request_id})
            span.set_attribute(http_attributes.HTTP_RESPONSE_STATUS_CODE, response.status)
            metric_attributes: dict[str, str | int] = {
                key: attributes[key]
                for key in (http_attributes.HTTP_REQUEST_METHOD, http_attributes.HTTP_ROUTE)
                if key in attributes
            }
            metric_attributes[http_attributes.HTTP_RESPONSE_STATUS_CODE] = response.status
            if response.status >= 500:
                # A status code was sent, so the conventions use it as the error type.
                # The exception itself goes to the scrubbed log, not to a span event,
                # because its message may contain secrets.
                error_type = str(response.status)
                span.set_status(Status(StatusCode.ERROR))
                span.set_attribute(error_attributes.ERROR_TYPE, error_type)
                metric_attributes[error_attributes.ERROR_TYPE] = error_type
            elapsed = self._clock() - start
            self._duration.record(elapsed, metric_attributes)
            logs.event(
                self._log,
                logging.INFO,
                "request.completed",
                f"{name} {response.status}",
                request_id=request_id,
                route=request.route,
                status=response.status,
                duration_s=round(elapsed, 6),
            )
        response.headers["x-request-id"] = request_id
        return response

    def _dispatch(self, request: Request, request_id: str) -> Response:
        if request.method == "GET" and request.route == "/orders/{order_id}":
            order_id = request.params["order_id"]
            if order_id == "broken":
                raise RuntimeError(
                    "query failed: postgres://app:hunter2@db/orders password=hunter2"
                )
            return Response(200, {"id": order_id})
        if request.method == "POST" and request.route == "/orders/{order_id}/export":
            return self._export(request, request_id)
        return Response(404, {"error": "not found", "request_id": request_id})

    def _export(self, request: Request, request_id: str) -> Response:
        if not request.actor or not request.tenant:
            return Response(401, {"error": "authentication required", "request_id": request_id})
        order_id = request.params["order_id"]
        job_id = self._new_id()
        with self._tracer.start_as_current_span(
            f"send {EXPORT_QUEUE}",
            kind=SpanKind.PRODUCER,
            attributes={
                "messaging.operation.name": "send",
                "messaging.destination.name": EXPORT_QUEUE,
                "messaging.message.id": job_id,
            },
        ):
            headers = propagation.inject({"x-request-id": request_id})
            self.jobs.append(
                Job(
                    id=job_id,
                    queue=EXPORT_QUEUE,
                    payload={"order_id": order_id, "tenant": request.tenant},
                    headers=headers,
                    enqueued_at=self._clock(),
                )
            )
        logs.audit(
            self._audit,
            actor=request.actor,
            action="order.export.requested",
            resource=f"order/{order_id}",
            tenant=request.tenant,
            outcome="success",
            request_id=request_id,
            job_id=job_id,
        )
        return Response(
            202, {"job_id": job_id, "status_url": f"/jobs/{job_id}", "request_id": request_id}
        )
