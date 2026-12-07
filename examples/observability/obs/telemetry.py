"""OpenTelemetry tracer and meter providers with the limits this standard asks for.

- Spans: parent-based ratio sampling, bounded attribute count and length.
- Metrics: explicit histogram buckets from the HTTP semantic conventions, an allow-list
  of attribute keys per instrument, and a cardinality limit per metric stream.

Exporters are in memory so tests can read what would be sent to a collector.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from opentelemetry.metrics import Meter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.metrics.view import ExplicitBucketHistogramAggregation, View
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, SpanLimits, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.sdk.trace.sampling import ParentBased, TraceIdRatioBased
from opentelemetry.semconv.attributes import (
    deployment_attributes,
    error_attributes,
    http_attributes,
    service_attributes,
    url_attributes,
)
from opentelemetry.semconv.metrics import http_metrics
from opentelemetry.trace import Tracer

# Boundaries the HTTP semantic conventions recommend for http.server.request.duration.
DURATION_BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.25, 0.5, 0.75, 1.0, 2.5, 5.0, 7.5, 10.0)

HTTP_DURATION = http_metrics.HTTP_SERVER_REQUEST_DURATION
JOB_DURATION = "messaging.process.duration"  # messaging conventions are still in development

HTTP_METRIC_KEYS = frozenset(
    {
        http_attributes.HTTP_REQUEST_METHOD,
        http_attributes.HTTP_ROUTE,
        http_attributes.HTTP_RESPONSE_STATUS_CODE,
        error_attributes.ERROR_TYPE,
        url_attributes.URL_SCHEME,
    }
)
JOB_METRIC_KEYS = frozenset(
    {"messaging.destination.name", "messaging.operation.name", error_attributes.ERROR_TYPE}
)

MAX_SPAN_ATTRIBUTES = 32
MAX_ATTRIBUTE_LENGTH = 256
OVERFLOW = "otel.metric.overflow"


@dataclass
class Telemetry:
    tracer: Tracer
    meter: Meter
    spans: InMemorySpanExporter
    metrics: InMemoryMetricReader
    tracer_provider: TracerProvider
    meter_provider: MeterProvider

    def finished_spans(self) -> list[ReadableSpan]:
        return list(self.spans.get_finished_spans())

    def points(self, name: str) -> list[Any]:
        """Data points of one metric from a fresh collection, empty if it has none."""
        data = self.metrics.get_metrics_data()
        if data is None:
            return []
        return [
            point
            for resource_metrics in data.resource_metrics
            for scope_metrics in resource_metrics.scope_metrics
            for metric in scope_metrics.metrics
            if metric.name == name
            for point in metric.data.data_points
        ]

    def shutdown(self) -> None:
        self.tracer_provider.shutdown()
        self.meter_provider.shutdown()


def _histogram_view(name: str, keys: Iterable[str], cardinality_limit: int) -> View:
    return View(
        instrument_name=name,
        attribute_keys=set(keys),
        aggregation=ExplicitBucketHistogramAggregation(boundaries=DURATION_BUCKETS),
        aggregation_cardinality_limit=cardinality_limit,
    )


def build(
    *,
    service: str,
    version: str,
    environment: str,
    sample_ratio: float = 1.0,
    cardinality_limit: int = 100,
    extra_exporter: SpanExporter | None = None,
) -> Telemetry:
    resource = Resource.create(
        {
            service_attributes.SERVICE_NAME: service,
            service_attributes.SERVICE_VERSION: version,
            deployment_attributes.DEPLOYMENT_ENVIRONMENT_NAME: environment,
        }
    )
    spans = InMemorySpanExporter()
    tracer_provider = TracerProvider(
        resource=resource,
        sampler=ParentBased(root=TraceIdRatioBased(sample_ratio)),
        span_limits=SpanLimits(
            max_span_attributes=MAX_SPAN_ATTRIBUTES,
            max_span_attribute_length=MAX_ATTRIBUTE_LENGTH,
        ),
    )
    tracer_provider.add_span_processor(SimpleSpanProcessor(spans))
    if extra_exporter is not None:
        tracer_provider.add_span_processor(SimpleSpanProcessor(extra_exporter))

    metrics = InMemoryMetricReader()
    meter_provider = MeterProvider(
        resource=resource,
        metric_readers=[metrics],
        views=[
            _histogram_view(HTTP_DURATION, HTTP_METRIC_KEYS, cardinality_limit),
            _histogram_view(JOB_DURATION, JOB_METRIC_KEYS, cardinality_limit),
        ],
    )
    return Telemetry(
        tracer=tracer_provider.get_tracer("engineering-standard.observability", version),
        meter=meter_provider.get_meter("engineering-standard.observability", version),
        spans=spans,
        metrics=metrics,
        tracer_provider=tracer_provider,
        meter_provider=meter_provider,
    )
