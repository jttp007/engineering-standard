# Observability examples

Executable evidence for the [backend observability standard](../../04-backend/observability.md). Unlike the other Python examples, this one depends on the OpenTelemetry SDK (`opentelemetry-sdk` 1.46.1, pinned in `requirements.lock`), so the spans, links, sampling, and metric limits under test are the real SDK's behaviour. Exporters are in memory: the tests read exactly what would be sent to a collector. No network is used.

## What it contains

| File | What it does |
| --- | --- |
| `obs/telemetry.py` | Builds the tracer and meter providers: a resource with `service.name`, `service.version`, and `deployment.environment.name`; parent-based ratio sampling; at most 32 span attributes of at most 256 characters; and views that give the HTTP and job duration histograms the bucket boundaries from the HTTP semantic conventions, an allow-list of attribute keys, and a cardinality limit per metric stream. |
| `obs/propagation.py` | W3C Trace Context at the trust boundary. A trusted caller continues its trace and sampling decision; an untrusted caller gets a new trace with a span link to theirs, so it cannot choose our trace ids or force sampling. Header names are case-insensitive, and a `tracestate` longer than 512 characters is dropped. |
| `obs/logs.py` | One JSON object per log record with stable top-level fields (time in UTC, severity, service, environment, event name, message, trace and span ids) that event fields cannot overwrite; redaction of sensitive keys at any depth and of bearer tokens, `key=value` secrets, URL credentials, and query-string values in text and stack traces; and audit events with required actor, action, resource, tenant, and outcome. |
| `obs/app.py` | A request handler: one `SERVER` span named after the route template with HTTP semantic-convention attributes, `ERROR` status and `error.type` (the status code) only for 5xx, one completion log line, a generic 500 body with the cause logged once, request ids validated before they are echoed, an untraced health check that returns only its status, an audit event for the state-changing action, and a `PRODUCER` span whose context is injected into the job it enqueues. |
| `obs/worker.py` | Processes a job in a `CONSUMER` span that starts a new trace and links to the producer span, records the job duration with bounded attributes, and logs with the request id the job carried. |

## What the tests check

| Test file | Checks |
| --- | --- |
| `test_propagation.py` (25) | A trusted caller's trace is continued with the right parent; an untrusted caller gets a new trace and a link; eight malformed headers from the W3C rules (version `ff`, all-zero ids, uppercase hex, too short, extra fields in version 00, garbage, empty) start a fresh trace for trusted and untrusted callers alike; a higher version is parsed and sent on as version 00; header names are case-insensitive; `tracestate` is kept when small and dropped when over 512 characters, and the SDK discards a list of more than 32 members; at a sampling ratio of zero an untrusted `sampled` flag is ignored while a trusted one is honoured; new root traces carry the Level 2 random-trace-id flag (`03`). |
| `test_logs.py` (17) | Stable fields with UTC timestamps and trace ids inside a span only; event fields cannot overwrite reserved ones; sensitive keys are redacted in nested objects and lists; bearer tokens, passwords, tokens in URLs, and connection-string passwords are removed from text; query values are removed from paths; exceptions are logged with their type and a scrubbed stack trace; audit events carry who, what, and the outcome, and incomplete ones are rejected. |
| `test_app.py` (12) | The server span's name, kind, attributes, and status; 4xx responses and unmatched routes leave the span status unset and keep raw paths out of the span name; an unhandled error returns a generic body, sets `error.type` to the status code as the conventions require, logs once at `ERROR` with the trace id, never logs the password, and adds no exception event (whose message would be unscrubbed) to the span; request ids are echoed only when they match a safe pattern; the export enqueues a job whose `traceparent` is the producer span's and audits the action; one log line per request; the health check has no span, no log, and no detail; the duration histogram uses the semantic-convention buckets and keeps one series for many order ids; 50 unmatched paths make one series; a 5,000-character user agent is cut to 256; an untrusted `traceparent` becomes a link; at a sampling ratio of zero and a diagnostic level of `WARNING`, no span or diagnostic log is kept but the audit event still is, with a trace id. |
| `test_worker.py` (5) | The job runs in a new trace with a link to the producer span and messaging attributes; request and job logs share the request id; a failed job marks its span, log, and metric with `error.type`; the message id never becomes a metric attribute; jobs with missing or malformed trace headers still run, without a link. |
| `test_telemetry.py` (4) | Views drop attributes outside the allow-list (a user id and a raw path); with a limit of five, twenty series become five plus one `otel.metric.overflow` point and the total count stays correct; an exporter that raises does not fail the request; the resource names the service, version, and environment. |

## Run it

Python 3.12 or newer.

```bash
cd examples/observability
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.lock
pytest && ruff format --check . && ruff check . && mypy
```

## Recorded result

On 2026-12-07 in a Linux container: 63 passed on Python 3.14.6 and on Python 3.12.3 with OpenTelemetry API and SDK 1.46.1 and semantic conventions 0.67b1. Tools: pytest 9.2.0, Ruff 0.17.6, mypy 2.4.1 (strict).

Thirty-nine mutations each failed at least one test: untrusted callers continuing the trace; no link for untrusted callers; case-sensitive header names; no `tracestate` size guard; an invalid context treated as valid; case-sensitive sensitive keys; lists not scrubbed; bearer tokens, `key=value` secrets, URL credentials, and query values kept; event fields overwriting reserved fields; no trace id in logs; stack traces not scrubbed; any audit outcome accepted; audit events without an actor; a health check that discloses topology; any request id echoed; the raw path in the span name; client errors marked as failures; no error type on the metric; exception text sent to the client; failures logged at debug level; the exception recorded as a span event; the inbound link dropped; query values on spans; the job's context taken from the server span instead of the producer span; the request id not carried by the job; no audit event; the raw path as the route label; the job parented to the request; no link to the producer; a failed job's span not marked; job logs losing the request id; sampling that ignores trusted parents; the wrong buckets; no cardinality limit; no attribute allow-list; and unbounded attribute length.

Two of them survived the first version of the tests and tests were tightened: failures logged at debug level (the severity was not asserted) and the wrong buckets (the test compared the buckets with the same constant the code uses; it now compares them with the list from the semantic conventions). A fortieth mutation, adding the message id to the job metric's attributes, changes nothing because the view's allow-list drops it; that is the view's purpose, and removing the allow-list is one of the caught mutations.

## Limits

- Spans and metrics go to in-memory exporters. No OTLP exporter, collector, batch processor queue, or back end is exercised, so export retries, queue overflow, and data loss under back-pressure are untested.
- The handler is a function, not a web framework; real services should use the framework's OpenTelemetry instrumentation and check that it produces the same attributes, span names, and status rules.
- Logs are written with the standard `logging` module and a JSON formatter, not through the OpenTelemetry logs bridge. Redaction is pattern-based and is a second line of defence.
- Messaging semantic conventions are still in development, so the messaging attribute names may change; the HTTP attributes used here are stable.
- Only Python is exercised. Other SDKs differ in defaults (for example, how they treat more than 32 `tracestate` members).
