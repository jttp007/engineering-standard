---
id: backend.baseline
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-06
next_review: 2027-06-06
---
# Backend engineering baseline

## Objective

Make server-side behavior secure, observable, bounded, recoverable, and compatible.

## Scope

Applies to request/response services, internal application components, and backend workers. Protocol selection is covered by [API and integration architecture](../01-architecture/api-integration-architecture.md); this page covers implementation. Use [API design](api-design.md), [data integration](data-integration.md), [background processing](background-processing.md), [observability](observability.md), [payment integration](payment-integration.md), [money and ledgers](money-and-ledgers.md), [regional payments](regional-payments.md), and the relevant [security](../06-security/security-baseline.md), [database](../05-databases/database-baseline.md), and [reliability](../12-reliability-and-sre/reliability-baseline.md) standards for detailed controls.

## Requirements

### Architecture and request lifecycle

- A backend MUST have explicit composition and ownership boundaries. Keep transport parsing, protocol concerns, and response mapping at the edge; keep business invariants in domain/application behavior; isolate persistence and external services where that boundary improves independent change or testing. Do not add layers that only forward arguments.
- Handlers MUST orchestrate a use case and MUST NOT become the only location where a business invariant is enforced if another entry point can perform the same operation. Put shared invariants in an application/domain boundary callable by HTTP, RPC, jobs, and scheduled tasks.
- Use dependency injection when it makes dependencies, resource ownership, configuration, or test substitution explicit. Prefer constructor or function parameters and a composition root. Avoid hidden service locators, global mutable request state, and container lookups from domain code. A small function may receive dependencies directly without a framework container.
- Middleware/interceptors/filters MUST be limited to cross-cutting concerns with clear ordering and failure behavior. Document which layer authenticates, authorizes, validates, logs, translates errors, and releases resources. Keep business decisions in the use case that owns them.
- A request lifecycle SHOULD be traceable from ingress through authentication, authorization, validation, application work, persistence/dependency calls, and response mapping. Each step MUST preserve cancellation and the remaining deadline where supported.

### Boundaries, validation, and errors

- Treat network, queue, file, database, configuration, and third-party values as untrusted until parsed and validated. Enforce type, length, range, format, nesting, collection-count, and total-work limits at the boundary.
- Separate transport schemas from persistence models when their contracts, privacy, or evolution needs differ. Serialize through explicit response types or allowlists; never expose internal objects by default.
- Translate known domain outcomes into stable caller-safe protocol errors at the transport boundary. Do not expose stack traces, SQL, tokens, secrets, personal data, or internal topology. Preserve full diagnostic detail only in access-controlled telemetry with redaction.
- Validate security-sensitive configuration at startup and fail closed when a required key, issuer, audience, database, or queue setting is absent or malformed. Keep secrets out of source, error messages, and logs.

### Concurrency, asynchronous work, and resource bounds

- Shared state MUST have an explicit synchronization/ownership model. Use transactions, constraints, locks, immutable values, or concurrency-safe primitives to protect invariants; do not rely on request scheduling or process-local state for cross-instance correctness.
- Async I/O MUST use non-blocking operations on the event loop/runtime scheduler. Move CPU-heavy or blocking work to a bounded worker pool or separate worker process after measuring. Every task MUST have an owner, cancellation/timeout behavior, and a visible outcome; do not launch untracked fire-and-forget work from a request.
- Bound request bodies, query complexity, worker concurrency, queues, outbound connections, database pools, buffers, and per-request fan-out. Size limits from workload and service capacity; reject or shed work before exhaustion.
- Set an overall deadline for inbound work and shorter explicit timeouts for dependencies. Retry only classified transient failures, only when the operation is safe/idempotent, with jitter and a total attempt/deadline budget. Do not multiply retries across layers without calculating the total load.
- Use circuit breakers, bulkheads, or graceful degradation when dependency behavior and failure isolation justify them. Define what data/functions may degrade and how operators detect it. Do not serve stale or partial protected data without a policy.

### Performance and capacity

- Prevent N+1 database/service access by measuring query and dependency counts for representative request paths; use batching/eager loading only where it preserves authorization and result semantics.
- Profile representative workloads before optimizing. Record latency percentiles, throughput, error rate, CPU, memory, event-loop/thread-pool saturation, pool wait, and queue age; identify the bottleneck and workload before selecting a fix.
- Use caching only with explicit ownership, freshness/TTL, invalidation, stampede protection, authorization-aware keys, and behavior during cache outage. A cache is not a source of truth unless the system explicitly assigns it that role.
- Prefer async I/O for workloads dominated by supported non-blocking network/database operations. Async syntax does not remove CPU, memory, connection, or downstream capacity limits.
- Set service and dependency capacity from measured workload, safety margin, and deployment replica totals. A per-process setting MUST NOT be treated as a global resource limit.

### Identity and audit

Authenticate at a defined trust boundary, authorize every operation and resource on the server, and include tenant scope in data access, background work, caches, and exports. Apply the [authentication](../06-security/authentication.md) and [authorization](../06-security/authorization.md) standards; an authenticated principal or role is not proof of resource permission. Emit safe, attributable audit events for security-sensitive changes.

## Recommended practices

- Prefer a modular application with cohesive boundaries before adopting distributed services. Split deployment units only for evidenced ownership, isolation, scaling, regulatory, or availability needs.
- Model critical request and job flows with explicit states and outcomes. Make retries and duplicate delivery harmless where callers, networks, or queues may redeliver.
- Use a maintained protocol/client library and runtime-supported framework versions. Lock dependency resolution and review upgrade and end-of-support notices.
- Define health endpoints by purpose: liveness reports whether a process can continue; readiness reports whether it should receive work. Dependency checks in liveness can cause restart loops during an upstream outage.

## Verification checklist

- Follow one request/job from boundary to side effect and identify the invariant owner.
- Test malformed/oversized input, unauthenticated and unauthorized access, cross-tenant access, dependency timeout, cancellation, duplicate delivery, and safe error/log behavior where applicable.
- Exercise pool/queue/concurrency limits and shutdown behavior under load or controlled failure.
- Verify configuration fails at startup for missing security-sensitive values and has no insecure production default.
- Inspect metrics, logs, traces, and audit events for correlation, useful outcomes, secret/PII leakage, and excessive cardinality.

## AI agent instructions

Before changing a backend, identify its entry points, business invariants, resource owners, identity and tenant boundaries, side effects, deadlines, concurrency model, lifecycle, and existing tests. Follow the narrowest topic pages linked above. Do not introduce a layer, queue, cache, retry, or service split without a concrete need. Add positive and negative tests for changed critical behavior, run the repository/project checks available, and report unverified production assumptions.

## References

- [HTTP Semantics, RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html), June 2022; request method and response semantics reviewed 2026-12-06.
- [OpenTelemetry specifications](https://opentelemetry.io/docs/specs/), specification 1.63.0 and semantic conventions 1.45.0 listed on 2026-12-06; verify language SDK stability and exporter compatibility before selection.
- [gRPC deadlines](https://grpc.io/docs/guides/deadlines/) and [cancellation](https://grpc.io/docs/guides/cancellation/), official documentation reviewed 2026-12-06.
- [OWASP API Security Top 10:2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/), reviewed 2026-12-06; apply as risk guidance, not a compliance claim.
- [Performance baseline](../11-performance-and-scaling/performance-baseline.md), reviewed 2026-12-06.

## Last reviewed

2026-12-06
