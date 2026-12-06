---
id: backend.baseline
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Backend engineering baseline

## Objective

Make server-side behavior secure, observable, bounded, and compatible.

## Requirements

Keep transport parsing and response mapping at the edge; put business invariants in domain/application code; isolate persistence and external services behind clear ownership boundaries where that improves changeability. Avoid adding layers that only forward arguments.

Validate untrusted payloads, enforce authorization server-side for every operation and object, and apply request size, concurrency, and execution limits. Set explicit deadlines for outbound calls. Use bounded connection pools and queues. Retry only safe, transient failures with jitter and an overall deadline. Make side effects idempotent or deduplicated when callers can retry.

For background work, persist job state, define delivery semantics, visibility timeout, retry/backoff, poison-message handling, ordering requirements, cancellation, and operational ownership. Do not promise exactly-once processing without explaining its end-to-end limits.

For queues, define maximum message size, retention, dead-letter behavior, replay policy, and tenant isolation. Consumers should be idempotent where redelivery is possible. Use an outbox when a database commit and event publication must remain consistent.

Use transactions for invariants within a data owner. Define concurrency behavior with optimistic versions, row locks, uniqueness constraints, or another justified mechanism. Validate configuration at startup and fail closed for missing security-sensitive values.

Use a cache only with explicit ownership, TTL/freshness, invalidation, stampede protection, and outage behavior. Apply per-principal or per-resource rate limits where abuse or fairness requires them; bound the work allowed before throttling.

## Security and observability

Use established authentication libraries and centralized authorization policy. Protect secrets through managed configuration, minimize PII, and record safe audit events for sensitive operations. Emit structured request and job context, latency, outcomes, and dependency health.

## AI agent instructions

Trace request to side effect. Check object-level authorization, duplicate requests, partial failure, deadlines, resource limits, and safe logs.

## References

- [API design](api-design.md)
- [Security baseline](../06-security/security-baseline.md)

## Last reviewed

2026-12-05
