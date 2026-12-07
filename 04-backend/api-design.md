---
id: backend.api-design
status: draft
owner: API Standards Maintainer
last_reviewed: 2026-12-06
next_review: 2027-06-06
---
# API design

## Objective

Create stable, secure contracts that clients can use and operators can support.

## Scope

This page covers API contract design and implementation. Use [API and integration architecture](../01-architecture/api-integration-architecture.md) to choose REST-style HTTP, GraphQL, gRPC, webhooks, or asynchronous messaging; use the [API security standard](../06-security/api-security.md) for the threat control baseline.

## Requirements

### API-first contract

- For a new or materially changed public API, define and review its operations, schemas, authentication, authorization, error behavior, limits, consistency, and compatibility before or alongside implementation. Treat the contract as a reviewed artifact and test that implementation conforms to it.
- Publish an OpenAPI description for HTTP APIs when consumers or tooling benefit from it. Pin a supported OpenAPI feature set and compatible tooling; on 2026-12-06 the latest published version was 3.2.1. Do not upgrade the contract dialect without confirming generators, validators, gateways, and clients support it.
- Document representative success, validation, authorization, conflict, throttling, and dependency-failure responses. Keep examples synthetic and consistent with actual behavior.

### REST and HTTP

- Model stable domain resources and use HTTP methods/status codes according to [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html). Define whether each write is idempotent and what a retry after a lost response means.
- Return a consistent machine-readable error contract, preferably [RFC 9457 Problem Details](https://www.rfc-editor.org/rfc/rfc9457.html) or a documented equivalent. Include a safe support/correlation identifier; do not return exception text or sensitive validation input.
- Use conditional requests and entity tags or explicit version fields to prevent lost updates where concurrent edits matter. Return a documented conflict/precondition outcome without partially applying an invalid update.
- Allowlist filter and sort fields, define operators, enforce query/page/work limits, and use a stable tie-break order. Prefer cursor pagination when rows change during traversal or offsets become costly; use offset pagination when its simplicity fits a bounded, stable result set. A cursor MUST be opaque or integrity-protected and scoped to the caller, query, sort order, and relevant authorization context.
- Define caching per representation and principal. Use `Cache-Control`, validators, and `Vary` correctly; private or sensitive responses MUST NOT be shared-cacheable. Define freshness and invalidation before adding a server-side cache.

### GraphQL and gRPC

- **GraphQL:** authorize every resolver/object/property independently of schema visibility; cap request bytes, depth/complexity, aliases, batching, execution time, and result size. Prevent N+1 access with request-scoped batching only when it preserves authorization and error semantics. Specify mutation atomicity and distinguish expected domain outcomes from execution/transport errors. See [GraphQL best practices](https://graphql.org/learn/best-practices/) and the [API security standard](../06-security/api-security.md).
- **gRPC:** define protobuf service/message compatibility, authentication and per-method/resource authorization, status mapping, metadata limits, deadlines, cancellation, streaming limits, and retry policy. Callers SHOULD set realistic deadlines; server work SHOULD stop when cancellation is observed. Transport encryption does not provide application authorization. See the official [deadline](https://grpc.io/docs/guides/deadlines/) and [cancellation](https://grpc.io/docs/guides/cancellation/) guidance.
- GraphQL and gRPC contracts, generated code, and clients MUST be tested for compatibility; code generation does not replace review of authorization, bounds, or semantics.

### Compatibility and versioning

- Preserve behavior and representations when changes can be additive. Treat removal/renaming, stricter accepted input, changed authorization, changed enum meaning, altered ordering, and narrowed limits as potentially breaking.
- Version only when compatible evolution cannot serve the consumer need. Name the compatibility boundary (path, media type, schema/package, or event contract), migration owner, deprecation policy, support window, and removal criteria. Keep API, webhook, and message contracts independently versioned when they evolve independently.
- Use tolerant readers only for explicitly safe unknown fields. Do not silently ignore unknown security-sensitive fields or accept ambiguous duplicate values.
- Deploy compatible readers before producers for rolling upgrades. Test old and new clients against changed contracts and provide migration notes for consumers.

### Idempotency, throttling, and side effects

- Use an idempotency key for a retryable operation whose effect could otherwise be duplicated. Bind the key to the authenticated principal/tenant and operation; persist a canonical request fingerprint, state, and safe response/result in the same transaction as the effect. Concurrent requests with the same key and same request MUST converge on one outcome. Reuse with a different request MUST return a documented conflict. Define in-progress behavior, expiry/retention, payload privacy, and recovery after partial failure. Payment-specific rules (keys derived from payment and refund records, provider webhooks, reconciliation) are in [payment integration](payment-integration.md).
- The server MUST NOT assume that a timeout means a write did not commit. Clients MUST NOT automatically retry non-idempotent requests unless the operation contract makes retries safe. These requirements follow the retry distinctions in RFC 9110; an idempotency key is an application-level contract, not a universal HTTP guarantee.
- Apply rate, concurrency, and cost limits at an enforcement point that has a correct shared view for the deployment. Partition by an appropriate principal, tenant, operation, and/or client identity; consider unauthenticated abuse and shared NAT addresses. Define burst behavior, response status, retry guidance, and behavior when the limiting store is unavailable. A per-process counter is not a fleet-wide quota.
- Return `429` or another documented status based on policy. The IETF `RateLimit` header fields remain an Internet-Draft (`draft-ietf-httpapi-ratelimit-headers-12`, checked 2026-12-06); do not present them as a finalized RFC. If adopted, pin the draft revision and tolerate clients that ignore the fields. `Retry-After` may communicate a retry delay where appropriate.

### Webhooks

- Treat webhook deliveries as untrusted, at-least-once input. Verify the provider's documented signature over the exact raw bytes and all required signed components before parsing or processing. The event/delivery identifier and timestamp used for replay checks MUST be cryptographically bound by that signature or covered signature input; otherwise an attacker may substitute an identifier to bypass deduplication. Use the provider's maintained verification library where available; do not invent a signature scheme. For HMAC, use a cryptographic HMAC implementation and constant-time comparison.
- Check timestamp freshness and persist a unique provider/event identifier before acknowledging acceptance. Make processing idempotent and durable; enqueue accepted work transactionally or use an outbox. Reject invalid signatures and stale requests without exposing key or comparison details. Duplicate valid events MUST NOT repeat the business effect.
- Bound body size, content type, event types, delivery time, key lookup, and retained replay identifiers. Support key rotation and record safe delivery outcome/latency. A successful acknowledgement means durable acceptance, not necessarily completed downstream work.

## Verification checklist

- Validate the published contract and run compatibility/diff checks with pinned tooling.
- Test allowed and denied functions, objects, properties, and tenants; malformed, oversized, unknown, and boundary values; pagination/filter limits; concurrent writes; duplicate and conflicting idempotency keys; throttling; caching headers; and stable error behavior.
- For webhooks, test valid and invalid signatures, wrong keys, modified bodies, stale timestamps, duplicate IDs, unsupported event types, store/queue failures, rotation, and safe logs.
- For GraphQL, test complexity/resource bounds, field/object authorization, partial errors, and N+1 behavior. For gRPC, test deadline expiry, cancellation propagation, status mapping, and old/new schema compatibility.

## AI agent instructions

Inspect existing contracts and consumers before editing. State whether the change is compatible, define retry/partial-failure semantics, and trace authorization to each resource. Keep schemas and implementation synchronized. Do not change generated output or published contract behavior without checking version/tool support and migration impact.

## References

- [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html), June 2022; methods, status, conditional requests, caching, and idempotent semantics reviewed 2026-12-06.
- [RFC 9457: Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html), July 2023; reviewed 2026-12-06.
- [OpenAPI Specification 3.2.1](https://spec.openapis.org/oas/v3.2.1.html), published 2026-09-10; current published version checked 2026-12-06.
- [GraphQL specification versions](https://spec.graphql.org/), September 2026 latest published edition checked 2026-12-06; a November 2026 working draft is not a release.
- [gRPC documentation](https://grpc.io/docs/), including [deadlines](https://grpc.io/docs/guides/deadlines/); reviewed 2026-12-06.
- [HTTP Message Signatures, RFC 9421](https://www.rfc-editor.org/rfc/rfc9421.html), February 2024; message coverage and replay considerations reviewed 2026-12-06. Provider webhook schemes can differ.
- [RateLimit header fields Internet-Draft](https://datatracker.ietf.org/doc/draft-ietf-httpapi-ratelimit-headers/), draft-12, November 2026; checked 2026-12-06 and subject to change.
- [OWASP API Security Top 10:2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/), reviewed 2026-12-06; use as security risk guidance, not a compliance statement.

## Last reviewed

2026-12-06
