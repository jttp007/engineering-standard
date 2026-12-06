---
id: architecture.api-integration
status: draft
owner: Architecture Maintainer
last_reviewed: 2026-12-06
next_review: 2027-12-06
---
# API and integration architecture

## Objective

Choose and evolve contracts between clients, services, partners, and asynchronous consumers so that security, failure, compatibility, and ownership are explicit. Select transport from the interaction and consumer needs; no protocol is universally superior.

For HTTP endpoint and API implementation requirements, see the [API design standard](../04-backend/api-design.md). This page focuses on system-level communication selection, cross-boundary contracts, and evolution.

## Contract-first workflow

1. Name the producer, consumers, contract owner, business operation/event, data classification, identity and authorization model, and support contact.
2. Define behavior and schema before implementation: inputs, outputs, validation, errors, limits, pagination/streaming, idempotency, timeouts/deadlines, consistency, and version policy.
3. Review the contract with representative consumers and threat-model boundary inputs, object access, resource exhaustion, replay, and sensitive fields.
4. Generate or validate implementation artifacts from the contract where practical; avoid a separate hand-maintained schema that silently drifts.
5. Add producer tests, consumer or consumer-driven contract tests, integration tests against real boundary behavior, and compatibility checks in CI.
6. Deploy compatible producer/consumer changes in a safe order. Observe adoption and errors; deprecate only with a communicated owner, timeline, and removal plan.

An OpenAPI, GraphQL schema, Protocol Buffers service definition, AsyncAPI description, or CloudEvents envelope can make a contract reviewable. A schema cannot express every business invariant or authorization rule, so document and test those separately.

## Select a communication pattern

| Pattern | Use when | Costs and cautions |
| --- | --- | --- |
| HTTP resource API (REST-style) | Consumers benefit from broadly interoperable HTTP semantics, resource-oriented operations, caching/conditional requests, and a public or partner contract. | Define resource and method semantics, errors, pagination, concurrency, authorization, cache behavior, and compatible evolution. REST is an architectural style; JSON over HTTP alone does not guarantee REST constraints. |
| GraphQL | Multiple clients need flexible, composed reads or a strongly typed query contract where clients select fields. | Bound query depth, cost, aliases/batching and execution time; address N+1 access, object/field authorization, caching, persisted operations, partial errors, and schema deprecation. Avoid exposing arbitrary expensive joins as a convenience API. |
| gRPC | Controlled service clients need generated typed contracts, efficient binary messages, streaming, or language-neutral RPC. | Plan protobuf field compatibility, deadlines/cancellation propagation, status mapping, load balancing, observability, browser/proxy constraints, and independent rollout. Use retries only for documented retryable operations and within a deadline. |
| Webhook | A producer must notify a consumer across an administrative or organizational boundary without a continuously polled request. | Treat delivery as delayed and repeated. Sign raw payloads, rotate keys, check timestamp/replay window, require TLS, provide event IDs, retry boundedly, and expose delivery/replay controls. Authenticate the receiver and defend sender-side callbacks against SSRF and unsafe redirects. |
| Message or event broker | Work can complete asynchronously and producers/consumers need buffering, fan-out, independent availability, or replay. | Adds broker operations, schema and retention governance, lag, duplicates, ordering limits, poison-message recovery, and eventual consistency. Do not use a queue to hide an unbounded backlog or to make an immediate read appear synchronous. |
| Direct service RPC | A caller needs a response as part of its workflow and both sides can meet a bounded latency and availability budget. | Couples availability and tail latency to dependencies; use deadlines, bounded fan-out, authorization, and explicit partial failure. Avoid long synchronous call chains. |

Prefer an in-process call or a single deployable module when a network boundary is not required. An API gateway can centralize edge concerns such as routing, TLS termination, request bounds, coarse rate limits, and telemetry, but business authorization and object-level policy remain enforced by the owning application/service. A gateway is not a trusted replacement for service identity or internal authorization.

## HTTP and REST-style contracts

Use standard HTTP method and status semantics; see [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110). Define stable resource identifiers, validation, conditional updates where concurrent writes matter, cursor pagination for mutable/large collections where it fits, and bounded filtering/sorting. Use a documented error shape such as [RFC 9457 Problem Details](https://www.rfc-editor.org/rfc/rfc9457).

Document which operations are safe to retry. Idempotent HTTP method semantics do not make every application side effect safe if implementation violates those semantics. For a retryable create/command, bind an idempotency key to principal, operation, and request fingerprint; store the accepted outcome atomically with the side effect; define expiration and key-reuse conflict behavior. A lost response leaves the caller uncertain whether a remote effect committed.

## GraphQL and gRPC

For GraphQL, authorize the resolved object and sensitive fields, not just the top-level route. Bound depth/complexity, resolver concurrency, response size, and execution time. Define partial-data/error behavior, mutation idempotency, batching/cache scope, schema deprecation, and telemetry that avoids logging sensitive query variables. Consult the [GraphQL schema](https://graphql.org/learn/schema/) and [query](https://graphql.org/learn/queries/) guidance.

For gRPC, define request/response or stream lifecycle, protobuf field and enum evolution, status semantics, metadata and identity propagation, message-size limits, flow control, and deadline/cancellation behavior. Never reuse removed protobuf field numbers; reserve removed field names when JSON or TextProto compatibility requires it. Propagate the remaining deadline rather than assigning every downstream call a fresh full timeout, and ensure work spawned for an RPC stops when cancellation is observed. Use gRPC’s [core concepts](https://grpc.io/docs/what-is-grpc/core-concepts/), [deadlines](https://grpc.io/docs/guides/deadlines/), and [retry](https://grpc.io/docs/guides/retry/) documentation for implementation-specific behavior. See the [Protocol Buffers compatibility guidance](https://protobuf.dev/programming-guides/proto3/#updating) for field rules.

## Webhooks and asynchronous messages

For webhooks/messages, define producer ownership, consumer responsibility, event ID, semantic meaning, schema/content type, tenant and correlation context, partition/key and ordering scope, size limits, privacy classification, retention, replay policy, and compatibility. Distinguish a command requesting an action from an event stating a fact. Include only necessary data; consumers must validate authorization and tenant context rather than treating message fields as grants.

### Illustrative versioned event contract

This fictional CloudEvents envelope records a fact after the Orders owner commits the order. It is a small contract example, not a required event shape:

```json
{
  "specversion": "1.0",
  "id": "evt_demo_01",
  "source": "urn:example:services:orders",
  "type": "com.example.orders.order-placed.v1",
  "subject": "order/ord_demo_01",
  "time": "2026-12-06T12:00:00Z",
  "datacontenttype": "application/json",
  "data": {
    "order_id": "ord_demo_01",
    "tenant_id": "tenant_demo_01",
    "item_count": 2
  }
}
```

The producer writes publication intent with the order transaction and may publish the same event ID again after a crash. Consumers deduplicate by event ID within the required replay horizon and commit that marker with their local effect. The tenant field is routing/business context, never an authorization grant. The version suffix is one local convention; the contract owner must define compatibility and deprecation rules.

Assume delivery can be duplicated and delayed unless the exact transport contract proves otherwise. Persist the consumer’s deduplication/inbox marker with the business effect, or explain an equivalent idempotency strategy. Acknowledge only after durable acceptance. Define retry budgets, exponential backoff with jitter, maximum age, dead-letter ownership, alerting, correction, and controlled replay. For producer state plus publish intent, use a transactionally written outbox as described in the [distributed-systems standard](distributed-systems.md).

At-least-once broker delivery is not the same as exactly-once business effect. State the broker’s guarantee boundary, transaction/ack assumptions, and consumer database boundary separately. Make a replay safe or require an auditable operator procedure.

## Compatibility, versioning, and evolution

Prefer compatible additive evolution, but verify behavior for strict readers and generated clients. Adding an optional field is not automatically safe if consumers reject unknown fields; adding an enum value can break exhaustive switches; tightening validation or changing defaults can break existing clients. Test actual supported generators and serialization formats.

Version the contract when a breaking change cannot be avoided. Keep version policy at the contract boundary (API, event, or message); do not assume URL versioning solves event compatibility. Use expand/contract migrations: deploy readers that accept old and new forms, begin producing the new form, observe consumers, then remove the old form after an agreed support window. Preserve old data readability or provide a backfill/replay plan.

Use schema compatibility checks and staged producer/consumer deployments. Record owner, version support, deprecation notice, deadline, adoption evidence, rollback route, and removal decision. Database schema changes must separately account for rolling deploys, locks, backfills, replicas, and rollback limitations.

## Security and operational requirements

Apply the [API security standard](../06-security/api-security.md), [authentication](../06-security/authentication.md), and [authorization](../06-security/authorization.md). Authenticate the caller/service, authorize each action and object at the owning boundary, derive tenant scope from trusted identity, validate every payload, limit request and response resources, and avoid leaking secrets or cross-tenant data in errors, traces, or dead letters. Protect webhook source and destination behavior, including signature validation, replay, SSRF, DNS changes, and redirects.

Set connection, request, idle, and stream deadlines; cap concurrency, payloads, queue depth, and fan-out. Use bounded retries with jitter only for safe/retryable operations; combine timeout budgets with circuit breakers and bulkheads where the failure model warrants them. Instrument latency, status/error classes, retries, saturation, queue age, duplicate/rejected messages, and consumer lag with low-cardinality labels. Avoid logging raw credentials or sensitive payloads.

## Verification strategy

- Unit-test request and schema validation, authorization policy, idempotency-key behavior, and event mapping.
- Check schema compatibility and generated-client compatibility against supported contract versions.
- Run producer/consumer contract tests and integration tests through actual HTTP/RPC/broker adapters, including auth, timeouts, duplicate delivery, ordering assumptions, and malformed payloads.
- Test webhook signature failure, replay, key rotation, receiver outage, retry exhaustion, and controlled replay.
- Test safe rollout across old/new producers and consumers; measure latency, throughput, resource saturation, and queue drain for representative load.
- Verify observability, redaction, retention, incident ownership, and recovery procedures.

Consumer-driven contract tests complement integration and end-to-end tests; they do not prove production network policy, identity configuration, availability, or every consumer behavior. Keep the contract provider-verifiable and name who owns each assertion.

## References

- [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9457: Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
- [OpenAPI Specification 3.2.1](https://spec.openapis.org/oas/v3.2.1.html) (latest published version checked 2026-12-06)
- [GraphQL: Schemas](https://graphql.org/learn/schema/), [Queries](https://graphql.org/learn/queries/), and [Mutations](https://graphql.org/learn/mutations/)
- [GraphQL security and demand control](https://graphql.org/learn/security/)
- [gRPC core concepts](https://grpc.io/docs/what-is-grpc/core-concepts/), [deadlines](https://grpc.io/docs/guides/deadlines/), and [retries](https://grpc.io/docs/guides/retry/)
- [Protocol Buffers proto3 compatibility guidance](https://protobuf.dev/programming-guides/proto3/#updating)
- [CloudEvents 1.0.2 specification](https://github.com/cloudevents/spec/blob/v1.0.2/cloudevents/spec.md)
- [Pact: consumer-driven contract testing](https://docs.pact.io/)
- [OWASP API Security](https://owasp.org/www-project-api-security/)

## Last reviewed

2026-12-06
