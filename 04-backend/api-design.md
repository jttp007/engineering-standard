---
id: backend.api-design
status: draft
owner: API Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# API design

## Objective

Create stable, secure contracts that callers can use and operators can support.

## Contract requirements

Define resources or operations, authorization, validation, error contract, pagination, sorting, filtering, idempotency, rate limits, timeouts, consistency, and compatibility. Publish an OpenAPI contract for HTTP APIs where appropriate and keep it aligned with behavior. Use RFC 9457 Problem Details or a documented equivalent for HTTP errors.

Use HTTP methods and status codes consistently. Avoid leaking whether protected records exist when policy requires concealment. Apply object-level and function-level authorization. Bound page sizes and query complexity. Use cursor pagination when datasets mutate or offsets become costly.

Version only when compatible evolution cannot satisfy consumers. Prefer additive optional fields, tolerant readers, and explicit deprecation timelines. Version webhooks/events as independent contracts. Authenticate webhook sources, verify signatures over raw bytes with constant-time comparison, protect against replay, and acknowledge only after durable acceptance.

## Protocol-specific guidance

- **REST/HTTP:** resource-oriented paths, correct method semantics, cache headers, conditional requests, and explicit concurrency control.
- **GraphQL:** authorize fields and objects, bound depth/complexity and execution time, avoid N+1 behavior, and define persisted-query and error policy.
- **gRPC:** define protobuf compatibility rules, deadlines, cancellation, metadata policy, and status mapping; do not assume transport encryption alone provides authorization.

## Idempotency and transactions

Use idempotency keys for operations whose clients may safely retry but that create a side effect. Bind keys to principal and operation, persist outcome atomically with the effect, and define retention and conflict behavior. A timeout does not prove that a server-side side effect did not occur.

## AI agent instructions

Inspect existing clients and contracts before editing. Treat API changes as compatibility work and include migration, tests, documentation, and security checks.

Use the [API security standard](../06-security/api-security.md) for threat controls such as request bounds, object/function authorization, SSRF, uploads, webhooks, and rate limiting. This page defines the contract and compatibility choices; the security page does not replace protocol-specific design review.

## References

- RFC 9110 HTTP Semantics: https://www.rfc-editor.org/rfc/rfc9110
- RFC 9457 Problem Details: https://www.rfc-editor.org/rfc/rfc9457
- OpenAPI Specification: https://spec.openapis.org/oas/latest.html
- OWASP API Security: https://owasp.org/www-project-api-security/

## Last reviewed

2026-12-05
