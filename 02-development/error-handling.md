---
id: development.error-handling
status: draft
owner: Development Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-12-05
---
# Error handling

## Objective

Make failures safe, actionable, diagnosable, and consistent across boundaries.

## Requirements

Distinguish expected domain outcomes, invalid input, authorization denial, transient dependency failure, and unexpected defects. Use typed errors, result values, or exceptions according to language conventions; do not mix control-flow styles arbitrarily. Preserve causal context internally. Translate implementation details into stable, safe external error contracts.

Never return secrets, stack traces, raw SQL, tokens, or private data in client errors. Log an error once at the boundary that can add useful context; avoid duplicate stack traces on each layer. Do not catch and discard unknown failures.

Retries must be bounded, deadline-aware, restricted to retryable transient errors, and safe under duplicate execution. Cancellation and timeouts must not be misreported as success. For partial work, report durable state and recovery action.

## Examples

Good: reject malformed input with a stable validation code and field-level message; log a request identifier and safe reason.

Bad: return HTTP success with an empty payload after any database exception; expose an exception string to an unauthenticated client.

## AI agent instructions

Trace error propagation and user-visible behavior. Add tests for expected errors and ensure unexpected failures remain observable.

## References

- RFC 9457 Problem Details for HTTP APIs: https://www.rfc-editor.org/rfc/rfc9457
- OWASP Error Handling Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html

## Last reviewed

2026-12-05
