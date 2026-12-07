---
id: backend.baseline
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Backend engineering baseline

## Objective

Make server-side behavior secure, observable, bounded, recoverable, and compatible. This page is the entry point for the backend section: it states the baseline every backend meets and routes to the detailed standards and the examples whose tests show each rule working.

## Scope

Applies to request/response services, internal application components, and backend workers. Protocol selection is covered by [API and integration architecture](../01-architecture/api-integration-architecture.md); this page covers implementation. Use [API design](api-design.md), [data integration](data-integration.md), [background processing](background-processing.md), [observability](observability.md), [payment integration](payment-integration.md), [money and ledgers](money-and-ledgers.md), [regional payments](regional-payments.md), and the relevant [security](../06-security/security-baseline.md), [database](../05-databases/database-baseline.md), and [reliability](../12-reliability-and-sre/reliability-baseline.md) standards for detailed controls.

## Current context (checked 2026-12-07)

- HTTP semantics are defined by RFC 9110 (June 2022) and machine-readable error bodies by RFC 9457 problem details (July 2023); see [error handling](../02-development/error-handling.md).
- The OWASP API Security Top 10:2023 is still the newest edition on the project's site, which has moved to api-security.owasp.org. Its first and fourth risks, broken object level authorization and unrestricted resource consumption, map directly to the authorization and resource-bound rules below.
- OpenTelemetry Specification 1.63.0 with semantic conventions 1.45.0 is current; the HTTP span and metric conventions are stable, so backends can rely on them for names and attributes ([observability](observability.md)).
- PostgreSQL 19 has been the current major version since 19 November 2026; engine-specific transaction and locking behavior is in [transactions and concurrency](../05-databases/transactions-and-concurrency.md).

## Engineering principles

- **One owner per invariant.** Each business rule lives in one place that every entry point (HTTP, RPC, jobs, schedules) goes through.
- **Untrusted until parsed.** Everything that crosses a process boundary is validated, bounded, and typed before use.
- **Everything is bounded.** Every wait has a deadline, every queue and pool a size, every retry a budget, every fan-out a limit.
- **Failure is explicit.** Every operation ends in a visible outcome: success, a caller-safe error, a retry, or a dead letter; nothing is fire-and-forget.
- **Correlated evidence.** A request can be followed through logs, traces, jobs, and audit events with one identifier.

## Where the rules are and what tests them

| Area | Standard | Tested example (each runs in CI) |
| --- | --- | --- |
| API contracts, versioning, idempotent requests | [API design](api-design.md) | [Secure FastAPI example](../examples/secure-fastapi/README.md) (Python 3.14): OpenAPI contract, tenant-scoped REST, transactional idempotency |
| Errors and failure responses | [Error handling](../02-development/error-handling.md) | [Error-handling example](../examples/error-handling/README.md): problem details, logging once with redaction, fail-closed checks |
| Transactions, outbox, inbox | [Data integration](data-integration.md) | [Background-job example](../examples/background-jobs/README.md): outbox, in-order relay, idempotent consumer |
| Jobs, retries, dead letters, schedules | [Background processing](background-processing.md) | Background-job example: leases with fencing tokens, backoff, dead letters, daylight-saving-safe schedules |
| Logs, traces, metrics, audit events | [Observability](observability.md) | [Observability example](../examples/observability/README.md): OpenTelemetry spans, trust-boundary propagation, bounded metrics |
| Deadlines, admission control, circuit breakers, graceful shutdown | [Overload and graceful degradation](../12-reliability-and-sre/overload-and-degradation.md), [timeouts and retries](../09-networking/timeouts-retries-and-load-balancing.md) | [Reliability example](../examples/reliability/README.md) and [networking example](../examples/networking/README.md): deadlines, bounded concurrency and queue wait, draining on loopback sockets, retry budgets |
| Payments and money | [Payment integration](payment-integration.md), [money and ledgers](money-and-ledgers.md) | [Payments example](../examples/payments/README.md): ledger, idempotency keys, webhook verification |
| Authentication and authorization | [Authentication](../06-security/authentication.md), [authorization](../06-security/authorization.md) | Secure FastAPI example: tenant and resource authorization tests |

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
- Bound request bodies, query complexity, worker concurrency, queues, outbound connections, database pools, buffers, and per-request fan-out. Size limits from workload and service capacity; reject or shed work before exhaustion. A pool or admission limit MUST have a bounded acquisition wait that also respects the request's deadline, after which the request gets a fast overload response.
- Set an overall deadline for inbound work and shorter explicit timeouts for dependencies. Retry only classified transient failures, only when the operation is safe/idempotent, with jitter and a total attempt/deadline budget. Do not multiply retries across layers without calculating the total load.
- Use circuit breakers, bulkheads, or graceful degradation when dependency behavior and failure isolation justify them. Define what data/functions may degrade and how operators detect it. Do not serve stale or partial protected data without a policy.

### Performance and capacity

- Prevent N+1 database/service access by measuring query and dependency counts for representative request paths; use batching/eager loading only where it preserves authorization and result semantics.
- Profile representative workloads before optimizing. Record latency percentiles, throughput, error rate, CPU, memory, event-loop/thread-pool saturation, pool wait, and queue age; identify the bottleneck and workload before selecting a fix.
- Use caching only with explicit ownership, freshness/TTL, invalidation, stampede protection, authorization-aware keys, and behavior during cache outage. A cache is not a source of truth unless the system explicitly assigns it that role.
- Prefer async I/O for workloads dominated by supported non-blocking network/database operations. Async syntax does not remove CPU, memory, connection, or downstream capacity limits.
- Set service and dependency capacity from measured workload, safety margin, and deployment replica totals. A per-process setting MUST NOT be treated as a global resource limit.

### Identity and audit

Authenticate at a defined trust boundary, authorize every operation and resource on the server, and include tenant scope in data access, background work, caches, and exports. Apply the [authentication](../06-security/authentication.md) and [authorization](../06-security/authorization.md) standards; an authenticated principal or role is not proof of resource permission. Emit safe, attributable audit events for security-sensitive changes, on a stream that diagnostic sampling and log levels do not affect.

### Lifecycle and shutdown

- Liveness reports only whether the process can continue; readiness reports whether this instance should receive work and fails while starting and draining. Dependency outages MUST NOT fail liveness.
- On shutdown, fail readiness, keep serving until load balancers have deregistered the instance, stop accepting new work, finish or release in-flight requests and job leases within a grace period, flush telemetry, and exit. Work cut off by a forced stop MUST be recoverable (a retried request, an expired lease).

## Recommended practices

- Prefer a modular application with cohesive boundaries before adopting distributed services. Split deployment units only for evidenced ownership, isolation, scaling, regulatory, or availability needs.
- Model critical request and job flows with explicit states and outcomes. Make retries and duplicate delivery harmless where callers, networks, or queues may redeliver.
- Use a maintained protocol/client library and runtime-supported framework versions. Lock dependency resolution and review upgrade and end-of-support notices.
- Keep health endpoints cheap and unauthenticated but uninformative: a status only, no versions, hosts, or dependency detail.

## Anti-patterns

- Business rules enforced only in an HTTP handler, so a job or another endpoint can bypass them.
- Layers that only forward arguments; service locators and global mutable request state.
- Unbounded request bodies, page sizes, fan-out, queues, or pools; waits without deadlines.
- Fire-and-forget tasks started from a request with no owner, timeout, or recorded outcome.
- Retrying at every layer, or retrying non-idempotent operations.
- Returning internal objects, stack traces, or SQL errors to callers.
- Liveness checks that call the database; shutdown that kills in-flight work without a way to recover it.
- A cache used as a source of truth without an explicit decision, or cache keys without tenant scope.

## Security considerations

Most backend vulnerabilities in the OWASP API Security Top 10:2023 come from missing server-side checks: object and property level authorization (API1, API3), function level authorization (API5), and unrestricted resource consumption (API4). Enforce them in the use case, not only in middleware, and test them with another tenant's identifiers. Validate configuration at startup and fail closed. Treat inbound trace and request ids as untrusted metadata. Keep secrets and personal data out of errors, logs, spans, and metric labels. See the [security baseline](../06-security/security-baseline.md) and [security review checklist](../16-checklists/security-review.md).

## Performance considerations

Measure before optimizing: latency percentiles from histograms, throughput, error rate, saturation (CPU, memory, event loop or thread pool, pool wait, queue age), and dependency counts per request. N+1 access, unbounded fan-out, and long transactions are the usual causes of backend latency; caching and async I/O help only after the bottleneck is known. Size pools and concurrency from downstream capacity divided across all replicas. See [measuring performance](../11-performance-and-scaling/measuring-performance.md) and [capacity planning](../11-performance-and-scaling/capacity-planning.md).

## Testing requirements

- Positive and negative tests for each critical use case, including another tenant's identifiers and a lower role.
- Malformed, oversized, and deeply nested input at every boundary.
- Dependency timeouts, deadline expiry, cancellation, and duplicate delivery.
- Pool, queue, and concurrency limits reached: requests get a fast, safe overload response.
- Startup with missing or malformed security configuration fails.
- Graceful shutdown with in-flight requests and leased jobs.
- Telemetry and error responses free of secrets and personal data.

## Verification checklist

- [ ] One request and one job are traced from boundary to side effect, and each invariant has one owner.
- [ ] Inputs are validated and bounded at every boundary; responses use explicit types.
- [ ] Every operation and resource is authorized on the server with tenant scope, including jobs and exports.
- [ ] Every wait has a deadline, every queue and pool a bound, every retry a budget at one layer.
- [ ] Overload produces fast 429 or 503 responses instead of timeouts.
- [ ] Configuration fails at startup when security-sensitive values are missing; there are no insecure production defaults.
- [ ] Liveness, readiness, and shutdown behave as specified; interrupted work is recoverable.
- [ ] Logs, traces, metrics, and audit events are correlated, bounded, and free of secrets.

## AI agent instructions

Before changing a backend, identify its entry points, business invariants, resource owners, identity and tenant boundaries, side effects, deadlines, concurrency model, lifecycle, and existing tests. Follow the narrowest topic pages linked above. Do not introduce a layer, queue, cache, retry, or service split without a concrete need. Add positive and negative tests for changed critical behavior, run the repository/project checks available, and report unverified production assumptions.

## References

- [HTTP Semantics, RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html), June 2022; request method and response semantics reviewed 2026-12-06.
- [OpenTelemetry specifications](https://opentelemetry.io/docs/specs/), specification 1.63.0 and semantic conventions 1.45.0 listed on 2026-12-06; verify language SDK stability and exporter compatibility before selection.
- [gRPC deadlines](https://grpc.io/docs/guides/deadlines/) and [cancellation](https://grpc.io/docs/guides/cancellation/), official documentation reviewed 2026-12-06.
- [OWASP API Security Top 10:2023](https://api-security.owasp.org/editions/2023/en/0x11-t10/), newest edition on the project site on 2026-12-07; apply as risk guidance, not a compliance claim.
- [Performance baseline](../11-performance-and-scaling/performance-baseline.md), reviewed 2026-12-06.

## Last reviewed

2026-12-07. Restructured as the backend section's entry page with routing to tested examples; the OWASP API Security Top 10 edition and the OpenTelemetry versions were checked on that date, the other references on 2026-12-06. A database connection pool itself is not exercised by any example; the reliability example's admission controller tests the same bounded-wait-then-reject behavior.
