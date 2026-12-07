---
id: backend.observability
status: draft
owner: Reliability Engineering
last_reviewed: 2026-12-06
next_review: 2027-06-06
---
# Backend observability

## Objective

Provide safe, correlated evidence to explain backend behavior and service health.

## Scope

Applies to request handlers, RPCs, dependencies, and background work. This page complements the [reliability baseline](../12-reliability-and-sre/reliability-baseline.md), [security baseline](../06-security/security-baseline.md), and [incident management](../12-reliability-and-sre/incident-management.md).

## Requirements

### Logs and correlation

- Emit structured records with stable field names and explicit event/outcome, timestamp, severity, service/environment, and safe operation context. Use a supported logging library/collector rather than assembling production log JSON by hand.
- Assign or validate a request identifier at ingress and return it for support correlation. Propagate W3C Trace Context (`traceparent`, and `tracestate` only as allowed) using a maintained instrumentation library. Treat remote trace context as untrusted metadata; never use it for authorization, tenant selection, sampling guarantees, or high-cardinality metric labels.
- Correlate logs with trace/span IDs and include job/message identity for asynchronous work. Preserve parent/trace context through queue headers when the system supports it, then create a new processing span rather than pretending a delayed worker is an HTTP child span with the same timing.
- Do not log authorization headers, cookies, raw session/access tokens, passwords, private keys, request bodies, or unrestricted query strings. Minimize and redact personal data; define retention and access for audit/security logs separately from diagnostic logs.
- A security audit event MUST capture who/what performed the action, tenant/resource scope where safe, action, result, and timestamp sufficient for investigation. Keep it distinct from debug logs and protect it against unauthorized alteration/deletion according to risk.

### Traces and OpenTelemetry

- Instrument inbound server operations, outbound dependencies, database calls, messaging, and high-value business operations with bounded span names and meaningful status/attributes. Propagate context across process boundaries with the W3C Trace Context format where supported.
- Prefer OpenTelemetry APIs/SDKs and semantic conventions to provider-specific instrumentation when compatible with the runtime. On 2026-12-06 the official specifications page listed OpenTelemetry Specification 1.63.0 and semantic conventions 1.45.0; language SDK/API stability differs, so pin and verify the selected implementation and exporter.
- Avoid recording secrets, unbounded user input, full SQL parameters, or personal data in span attributes/events. Sampling MUST NOT remove required security audit records or be treated as a complete record of all requests.
- Trace context from untrusted callers can influence trace correlation and volume. Apply trust-boundary policy, sampling/size limits, and context validation; start a new trace where policy requires isolation.

### Metrics and health

- Use metrics for aggregate behavior: request/job count, error class, latency distributions, saturation, queue age, pool wait, and dependency outcomes. Use bounded dimensions such as route template, method, result class, and dependency name; never use raw IDs or arbitrary user values as labels.
- Define user-centered service-level indicators and alert thresholds for the service's actual objectives; SLIs, SLOs, latency histograms, and burn-rate alerts are specified in [SLOs and alerting](../12-reliability-and-sre/slos-and-alerting.md). A health endpoint MUST have a clear readiness or liveness meaning and MUST NOT disclose secrets, topology, or detailed dependency state to unauthenticated callers.
- Monitor resource exhaustion indicators including thread/event-loop utilization, memory/CPU, open connections, pool wait, active work, queue depth/age, and rejected work. A healthy process response is not evidence that user transactions are succeeding.

## Recommended practices

- Use OpenTelemetry Collector or an equivalent managed collection pipeline to separate application instrumentation from exporter credentials, buffering, and routing when the deployment supports it.
- Define telemetry schemas, retention, sampling, redaction, and access controls as part of service ownership. Check cardinality and storage cost before adding dimensions or verbose spans.
- Use logs for discrete events, metrics for trends/alerts, traces for request/dependency causality, and audit events for accountability; one signal is not a substitute for the others.

## Verification checklist

- Follow a request through logs, spans, dependencies, and a resulting background job using one trace/correlation context.
- Test missing, malformed, oversized, and untrusted trace headers; verify context is not used for identity or policy and that outbound propagation is correct.
- Inspect representative success/failure telemetry for secret/PII leakage, useful error classes, bounded metric cardinality, sampling behavior, and exporter outage behavior.
- Confirm audit events survive diagnostic log sampling and have defined retention/access controls.

## AI agent instructions

Preserve correlation and meaningful telemetry when changing lifecycle or async boundaries. Do not add raw payloads or unbounded attributes to logs/spans/metrics. Keep audit events separate from sampled diagnostics. Verify the instrumentation SDK/exporter versions and report if a sample implements correlation only rather than full distributed spans.

## References

- [OpenTelemetry specifications](https://opentelemetry.io/docs/specs/), OpenTelemetry Specification 1.63.0, OTLP 1.12.0, and semantic conventions 1.45.0 listed 2026-12-06.
- [OpenTelemetry Context](https://opentelemetry.io/docs/specs/otel/context/) and [logs](https://opentelemetry.io/docs/specs/otel/logs/), reviewed 2026-12-06.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/), Recommendation of 2021-11-23; propagation and privacy provisions reviewed 2026-12-06.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html), reviewed 2026-12-06; apply with privacy, retention, and incident requirements.

## Last reviewed

2026-12-06
