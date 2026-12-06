---
id: backend.background-processing
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-06
next_review: 2027-06-06
---
# Background processing

## Objective

Make queued and scheduled work durable, bounded, observable, and safe to repeat.

## Scope

Applies to message consumers, task queues, worker pools, scheduled jobs, and asynchronous workflows. Use [data integration](data-integration.md) for transaction/outbox boundaries and [distributed systems](../01-architecture/distributed-systems.md) for delivery and consistency trade-offs.

## Requirements

### Job contract and ownership

- Every job type MUST define an owner, payload schema/version, tenant/security scope, expected duration, resource cost, deduplication key, side effects, retryable failures, maximum attempts/age, cancellation behavior, and terminal outcomes.
- Persist or durably enqueue accepted work before the API reports acceptance. A successful response MUST mean durable acceptance, not completion. Return an operation/job identifier and a status lookup path when callers need progress.
- Keep the message payload to identifiers and necessary immutable facts; fetch current sensitive data through an authorized data path. Do not trust a serialized role/tenant claim as current authorization. Recheck access or capture a reviewed authorization decision appropriate for the workflow.
- Workers MUST use least-privilege identities and enforce tenant/resource authorization for every read/write, export, notification, or callback.

### Delivery, duplicates, and ordering

- State whether the broker/worker offers at-most-once, at-least-once, or another delivery model and its documented scope. Assume duplicate delivery unless the end-to-end side effect is protected by an atomic mechanism.
- Make a consumer idempotent using a durable message/job identity and atomic state transition with its business effect, or an equivalent provider-supported deduplication contract. Keep deduplication state at least as long as redelivery/replay is possible.
- Require ordering only where the business invariant needs it. Define the ordering key/partition and what happens when one message fails; ordering can reduce throughput and a poison item can block a partition.
- Exactly-once delivery claims MUST specify the participating boundaries and failure cases. Broker-level deduplication does not prove an external email, payment, or database side effect occurred exactly once.

### Retry, visibility, and dead letters

- Classify errors into retryable, terminal, and operator-action outcomes. Retry only transient failures with bounded exponential backoff and jitter, a maximum attempt count, and an overall age/deadline. Do not retry cancellation, malformed payload, failed authorization, permanent constraint violation, or overload indefinitely.
- Set visibility/lease duration longer than normal processing but make lease extension and stale-worker recovery explicit for long tasks. Protect completion with a fencing token/version when two workers could own the same job after lease expiry.
- Send exhausted/poison messages to a dead-letter path with original identity, reason category, attempt count, safe diagnostic context, and trace context. Restrict access and retention because payloads may contain sensitive data.
- Define who triages, repairs, redrives, or discards dead-letter messages; replay MUST be authorized, auditable, bounded, and safe against duplicate effects.

### Backpressure, schedules, and shutdown

- Bound queue length, per-tenant admission, worker concurrency, prefetch, payload size, and downstream fan-out. When capacity is reached, apply a documented backpressure policy: reject new work, defer it, or shed lower-priority work.
- Monitor queue age/depth, active/failed/retried jobs, worker saturation, dead-letter growth, and schedule lag. Alert on user-impacting thresholds rather than a universal queue size.
- Scheduled tasks MUST define timezone, missed-run behavior, overlap policy, leader/partitioning strategy, idempotency, and how clock changes affect execution. A cron schedule alone does not prevent duplicate runs across replicas.
- On graceful shutdown, stop accepting new work, finish or safely release in-flight leases within a deadline, flush durable telemetry, and exit. Force termination MUST leave work recoverable.

### Transactional publication

When a database commit must publish a message, use a transactional outbox or a platform-supported atomic integration. The publisher and consumer must tolerate duplicate delivery. See [data integration](data-integration.md).

## Recommended practices

- Prefer a managed durable queue when it meets workload, data location, operational, and security requirements. A local in-memory queue is suitable only for ephemeral work whose loss on restart is acceptable.
- Keep handlers small: validate/version the envelope, establish trace/security context, invoke one use case, record an outcome, and acknowledge only after the defined durable transition.
- Use separate queues or concurrency budgets for jobs with different latency, resource, or failure characteristics to prevent one workload from starving another.

## Verification checklist

- Test duplicate and out-of-order delivery, crash before/after side effect and acknowledgement, retry exhaustion, dead-letter redrive, cancellation, lease expiry/two-worker races, tenant isolation, and graceful shutdown.
- Test overload and backpressure with realistic message sizes and downstream latency. Verify queue age and failures are visible in telemetry.
- For schedules, test timezone/DST policy, missed-run behavior, overlap across replicas, and idempotent rerun.

## AI agent instructions

Do not launch background tasks without durable ownership and shutdown behavior. Trace each job to its data and authorization boundaries. State delivery semantics and retryable errors, then test duplicates and partial failure. Do not claim “exactly once” from a broker feature alone.

## References

- [Distributed systems](../01-architecture/distributed-systems.md) and [data integration](data-integration.md), repository guidance reviewed 2026-12-06.
- [OpenTelemetry specifications](https://opentelemetry.io/docs/specs/), version 1.63.0 listed 2026-12-06; use supported context propagation for request-to-job correlation and verify the chosen SDK/exporter status.
- Verify queue, scheduler, and worker semantics against the selected product's current official documentation before implementation.

## Last reviewed

2026-12-06
