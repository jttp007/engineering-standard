---
id: backend.observability
status: draft
owner: Reliability Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Backend observability

## Objective

Provide safe, correlated evidence to explain backend behavior and service health.

## Scope

Applies to request handlers, RPCs, dependencies, and background work. This page complements the [reliability baseline](../12-reliability-and-sre/reliability-baseline.md), [SLOs and alerting](../12-reliability-and-sre/slos-and-alerting.md), the [security baseline](../06-security/security-baseline.md), [error handling](../02-development/error-handling.md), and [incident management](../12-reliability-and-sre/incident-management.md).

## Current context (checked 2026-12-07)

- **Versions.** The OpenTelemetry specifications page lists Specification 1.63.0, OTLP 1.12.0, and semantic conventions 1.45.0. The Python API and SDK are at 1.46.1 (semantic conventions package 0.67b1). Language SDKs differ in stability and defaults, so pin and verify the one you use.
- **HTTP conventions are stable; messaging conventions are not.** HTTP span conventions are marked Stable: a server span is named `{method} {http.route}`, or just `{method}` when no low-cardinality route is known, and instrumentation "MUST NOT default to using URI path" as the name. A 4xx response leaves a server span's status unset; a 5xx sets it to Error. `error.type` is the status code when one was sent, otherwise the exception type. Messaging span conventions are still in Development: a producer attaches a creation context to each message; a "process" span SHOULD link to it and MAY use it as its parent only for single messages.
- **Trace Context.** W3C Trace Context Level 1 is a Recommendation (23 November 2021). Level 2 is a Candidate Recommendation Draft (28 March 2024) that adds a `random-trace-id` flag; the OpenTelemetry Python SDK 1.46.1 already sets it, so its new root traces send trace flags `03`, not `01`. Parsers MUST ignore a `traceparent` with version `ff`, an all-zero trace or parent id, or uppercase hex, and SHOULD parse higher versions as version 00. A `tracestate` holds at most 32 members and vendors SHOULD propagate at least 512 characters of it.
- **Metric cardinality is capped by the SDK.** OpenTelemetry SDKs limit each metric stream to 2,000 attribute combinations by default and fold the rest into one point marked `otel.metric.overflow=true`, which keeps totals right but makes filtered queries undercount (OpenTelemetry blog, 6 August 2026). The Python SDK lets a view set a lower limit per instrument.
- **What not to log.** The OWASP Logging Cheat Sheet lists session identifiers, access tokens, passwords, database connection strings, URL user information and sensitive query values, encryption keys, and payment card data among the data that should not be recorded directly, and recommends structured formats such as JSON with carriage returns and line feeds removed from untrusted input.

## Engineering principles

- **Correlate by design.** Every log line, span, and job carries an id that leads to the others; the support team should need one search, not a guess.
- **Bounded by construction.** Names, labels, and attributes come from templates and allow-lists, not from user input, so cost and cardinality cannot explode.
- **Safe by default.** Redaction, truncation, and secret-free errors are part of the pipeline, not a reviewer's memory.
- **Accountability is not sampled.** Diagnostics can be sampled or dropped; audit events cannot.
- **Telemetry never breaks the product.** An exporter or collector failure costs data, not requests.

## Requirements

### Logs and correlation

- Emit structured records (JSON or the platform's structured format) with stable field names: timestamp in UTC, severity, service, environment, event name, message, and outcome where relevant. Event-specific fields MUST NOT overwrite these. Use a supported logging library or the OpenTelemetry logs bridge rather than assembling production log JSON by hand.
- Assign or validate a request identifier at ingress and return it for support correlation. Accept a caller's request id only if it matches a short, safe pattern; otherwise generate one.
- Propagate W3C Trace Context (`traceparent`, and `tracestate` only as allowed) using maintained instrumentation. Treat remote trace context as untrusted metadata: never use it for authentication, authorization, tenant selection, sampling guarantees, or metric labels.
- Include trace and span ids in every log record written inside a span, and the job or message id and originating request id in records for asynchronous work.
- Do not log authorization headers, cookies, session ids, access or refresh tokens, passwords, connection strings, private keys, card data, request bodies, or query-string values. Redact by key and by pattern, including in exception messages and stack traces. Minimize personal data and define retention and access for diagnostic logs.
- Log each failure once, at the boundary that handles it, with its cause; send the client a generic message (see [error handling](../02-development/error-handling.md)).

### Audit events

- A security audit event MUST capture the actor, action, resource, tenant where applicable, outcome, time, and a correlation id. Reject audit events that lack required fields.
- Write audit events to a separate stream that diagnostic log levels, sampling, and retention rules do not affect. Protect it against unauthorized alteration and deletion according to risk.

### Traces

- Instrument inbound server operations, outbound dependencies, database calls, messaging, and high-value business operations. Follow the stable semantic conventions for names, attributes, and status: route templates, never raw paths, in span names; 5xx marks a server span as an error, 4xx does not.
- From a trusted, authenticated caller, continue the trace and its sampling decision. From an untrusted caller, start a new trace and link to the caller's context so it cannot choose your trace ids or force sampling. Ignore malformed headers and limit `tracestate` size.
- For asynchronous work, inject the producer span's context into the message. Process the message in a consumer span that links to that context; start a new trace when processing is delayed or batched instead of extending the request's trace with a long gap.
- Bound span attributes (count and length). Do not record secrets, raw request or response bodies, full SQL parameters, or unscrubbed exception messages in attributes or events; keep the full error in the scrubbed log, correlated by trace id.
- Use parent-based sampling with a documented ratio. Sampling MUST NOT remove audit events, and sampled traces MUST NOT be treated as a complete record of requests.

### Metrics, health, and the pipeline

- Use metrics for aggregate behavior: request and job counts, error classes, latency distributions, saturation, queue age, pool wait, and dependency outcomes. Use the semantic-convention instrument names and histogram boundaries where they exist.
- Restrict metric attributes to an allow-list per instrument (route template, method, status code, error type, dependency or queue name). Never use ids, paths, e-mail addresses, or other user values as labels. Set a cardinality limit per stream and alert on overflow.
- Define user-centered SLIs and alerts in [SLOs and alerting](../12-reliability-and-sre/slos-and-alerting.md). A health endpoint MUST have a clear liveness or readiness meaning and MUST NOT disclose secrets, topology, or dependency detail to unauthenticated callers.
- Telemetry export MUST be asynchronous or fail-safe: an unreachable collector or a failing exporter drops or buffers telemetry within bounded memory and never fails or blocks requests.
- Resource attributes MUST identify `service.name`, `service.version`, and `deployment.environment.name`.

## Recommended practices

- Run an OpenTelemetry Collector (or a managed equivalent) to keep exporter credentials, buffering, sampling, redaction, and routing out of application code.
- Define telemetry schemas, retention, sampling, redaction, and access controls as part of service ownership. Check cardinality and storage cost before adding attributes or verbose spans.
- Use logs for discrete events, metrics for trends and alerts, traces for causality, and audit events for accountability; one signal does not replace another.
- Do not create spans or log lines for health probes; count them in metrics if needed.
- Prefer the framework's OpenTelemetry instrumentation over hand-written spans, and test that it produces the names and attributes this page requires.

## Implementation examples

The tested [observability examples](../examples/observability/README.md) use the OpenTelemetry Python SDK 1.46.1 with in-memory exporters. The trust boundary decides whether a caller's trace is continued:

```python
def inbound(headers, *, trusted):
    remote = remote_span_context(headers)          # case-insensitive; oversized tracestate dropped
    if not remote.is_valid:
        return Inbound(context=Context(), links=(), continued=False)
    if trusted:
        return Inbound(
            context=trace.set_span_in_context(trace.NonRecordingSpan(remote)),
            links=(),
            continued=True,
        )
    return Inbound(context=Context(), links=(Link(remote),), continued=False)
```

Views bound every metric before it leaves the process:

```python
View(
    instrument_name="http.server.request.duration",
    attribute_keys={"http.request.method", "http.route", "http.response.status_code",
                    "error.type", "url.scheme"},
    aggregation=ExplicitBucketHistogramAggregation(boundaries=(
        0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.25, 0.5, 0.75, 1, 2.5, 5, 7.5, 10)),
    aggregation_cardinality_limit=100,
)
```

The record below is illustrative; its fields are those the example's formatter writes. The tests show that 50 unmatched paths produce one metric series, that twenty values for an attribute limited to five series become five series plus one overflow point with the same total, that an untrusted `sampled` flag cannot force sampling, that a job runs in a new trace linked to its producer span while its logs share the request id, and that an audit event survives a sampling ratio of zero and a diagnostic log level of `WARNING`. A log record looks like this:

```json
{"deployment.environment.name": "prod", "duration_s": 0.05, "event.name": "request.completed",
 "logger": "orders.http", "message": "GET /orders/{order_id} 200", "request_id": "req-7",
 "route": "/orders/{order_id}", "service.name": "orders", "severity": "INFO",
 "span_id": "5d04ded84781433b", "status": 200, "timestamp": "2026-12-07T10:15:02.120+00:00",
 "trace_flags": "03", "trace_id": "dddb7d069bc80dfbcf1587a6f7d7e68f"}
```

## Anti-patterns

- Raw URL paths, user ids, or e-mail addresses as span names or metric labels.
- Trusting an inbound `traceparent` from the internet, or using it to select a tenant or skip authorization.
- Logging request bodies, headers, or full URLs "for debugging"; recording exception messages with credentials as span events.
- Marking every 4xx as a server error, which buries real failures and burns error budgets.
- Logging the same failure at every layer; free-text log lines that need regular expressions to parse.
- Health checks that report database hosts, versions, or dependency errors to anyone.
- Audit events written to the debug log, sampled, or deleted with diagnostic retention.
- A synchronous exporter that blocks or fails requests when the collector is down.

## Security considerations

Telemetry is a data store with copies of production data and an attack surface. Inbound trace headers are attacker-controlled: parse them strictly, limit their size, and keep them out of identity and policy decisions. Log injection is prevented by structured output that escapes control characters. Restrict who can read logs and traces, because they reveal internal structure and personal data; apply the same retention and data-subject rules as other stores. Health and metrics endpoints should not be public. See the [security baseline](../06-security/security-baseline.md).

## Performance considerations

Telemetry costs CPU, memory, network, and storage. Use batch span processors with bounded queues in production, sample traces at the head with parent-based sampling and, if needed, at the tail in the collector, and keep span attributes few and short. Histograms are cheaper than per-request logs for latency; a cardinality limit protects memory in the SDK and cost in the back end. Measure the overhead of instrumentation under load before enabling verbose spans on hot paths.

## Testing requirements

- Span names, kinds, attributes, and status for success, 4xx, 5xx, and unmatched routes.
- Trust-boundary behavior for valid, malformed, higher-version, and oversized trace headers from trusted and untrusted callers.
- Correlation from a request through a job: links, request ids, and trace ids in logs.
- Redaction of secrets in log fields, messages, and stack traces; no exception events with unscrubbed messages.
- Metric attribute allow-lists, cardinality overflow, and histogram boundaries.
- Audit events under zero sampling and quiet log levels; exporter failure without request failure.

## AI agent instructions

Preserve correlation and meaningful telemetry when changing lifecycle or asynchronous boundaries. Use route templates and allow-listed attributes; do not add raw payloads or unbounded attributes to logs, spans, or metrics. Keep audit events separate from sampled diagnostics. Verify the instrumentation SDK and exporter versions, and report whether an example creates real spans or only correlates logs.

## Verification checklist

- [ ] Logs are structured, carry trace, span, and request ids, and cannot have reserved fields overwritten.
- [ ] Secrets, tokens, connection strings, and query values are redacted in fields, messages, and stack traces.
- [ ] Server spans follow the stable HTTP conventions; 4xx is not an error, 5xx is.
- [ ] Untrusted trace context starts a new trace with a link; malformed headers are ignored.
- [ ] Jobs carry the producer context and request id; consumer spans link to the producer.
- [ ] Metric attributes are allow-listed, cardinality is limited, and overflow is alerted on.
- [ ] Audit events have required fields and survive sampling and log levels.
- [ ] Health endpoints disclose nothing beyond their status.
- [ ] Exporter or collector failure does not fail requests.

## References

- [OpenTelemetry specifications](https://opentelemetry.io/docs/specs/) (Specification 1.63.0, OTLP 1.12.0, semantic conventions 1.45.0; checked 2026-12-07)
- [OpenTelemetry semantic conventions for HTTP spans](https://opentelemetry.io/docs/specs/semconv/http/http-spans/) (Stable; checked 2026-12-07)
- [OpenTelemetry semantic conventions for messaging spans](https://opentelemetry.io/docs/specs/semconv/messaging/messaging-spans/) (Development; checked 2026-12-07)
- [Metric cardinality limits in OpenTelemetry: a practical guide](https://opentelemetry.io/blog/2026/cardinality-limits-in-opentelemetry/) (6 August 2026; checked 2026-12-07)
- [W3C Trace Context](https://www.w3.org/TR/trace-context/) (Recommendation, 23 November 2021) and [Trace Context Level 2](https://www.w3.org/TR/trace-context-2/) (Candidate Recommendation Draft, 28 March 2024; checked 2026-12-07)
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) (checked 2026-12-07)

## Last reviewed

2026-12-07. Sources checked on that date; SDK behavior (random-trace-id flag, `tracestate` limits, cardinality overflow) was observed with the OpenTelemetry Python SDK 1.46.1 in the example's tests. Review again when the messaging conventions become stable or Trace Context Level 2 becomes a Recommendation.
