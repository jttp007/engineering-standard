---
id: architecture.pattern-selection
status: draft
owner: Architecture Maintainer
last_reviewed: 2026-12-06
next_review: 2027-12-06
---
# Architecture patterns and implementation choices

## Objective

This page covers reusable implementation patterns and the reasons to choose them. It does not make any style mandatory. Use the [architecture principles](architecture-principles.md) to assess abstraction and [architecture styles](architecture-styles.md) for full style trade-offs. Use [system design](system-design.md) for workload/design trade-offs and [distributed systems](distributed-systems.md) for consistency, delivery, and failure behavior.

## Pattern selection

Before adopting a pattern, write down the problem, invariant or failure it addresses, simpler alternative, owner, and operating cost. Patterns are vocabulary for recurring solutions; they do not replace a domain model, an API contract, or a threat model.

| Pattern | Useful when | Warning |
| --- | --- | --- |
| **Adapter** | Translating an external protocol or data model into a stable internal contract. | Do not leak vendor DTOs across a boundary or wrap a stable in-process function without benefit. |
| **Anti-corruption layer** | A legacy or external model uses incompatible terms, invariants, or protocols. | Translation needs an owner and observability; otherwise it can hide semantic mismatches and failures. |
| **Repository** | Domain/application behavior needs a persistence boundary with meaningful aggregate or query semantics. | Avoid a generic CRUD repository per table that hides query cost, transaction scope, or ownership. |
| **Unit of Work** | Several changes must commit atomically within one data owner/transaction. | It does not make independent services atomic and should not span remote calls. |
| **Factory** | Construction validates invariants or chooses among meaningful implementations. | Do not centralize trivial constructors or create a factory for one fixed type with no policy. |
| **Strategy** | A small set of interchangeable policies is selected by explicit configuration or context. | Keep selection deterministic, auditable, and tested; avoid dynamic behavior that weakens security policy. |
| **Decorator** | Cross-cutting behavior can wrap a contract without changing its core semantics. | Ordering, retries, auth, and telemetry in stacks of decorators can be difficult to see; document order. |
| **Outbox** | A local database change and a message publication intent must not diverge. | Dispatcher delivery can repeat; consumers still need idempotency, monitoring, and replay procedures. |
| **Inbox / idempotent consumer** | Broker redelivery or retries can cause duplicate effects. | Deduplication keys and records need defined retention, transaction scope, and business semantics. |
| **Saga** | A long-running business transaction crosses independently owned data stores and can use compensating actions. | Compensation is a new business action, not rollback; expose pending/failed state and operator recovery. |
| **Bulkhead** | A slow or failing dependency must not exhaust all shared threads, connections, or capacity. | Separate pools consume resources and need limits/metrics; isolation does not fix the dependency. |
| **Circuit breaker** | Repeated calls to an unhealthy dependency waste capacity and delay recovery. | Breaker thresholds are workload-specific; callers need a useful fallback or explicit failure. |
| **Backpressure / bounded queue** | Producers can overwhelm consumers and the system needs an explicit admission policy. | A queue only delays overload if arrivals exceed service capacity; define reject, shed, or defer behavior. |
| **Strangler migration** | A legacy capability can be replaced gradually behind a routing or contract boundary. | Data ownership and rollback are usually harder than routing; avoid indefinite dual systems. |

## Transactions and side effects

Keep invariants that belong to one data owner inside one local transaction where practical. Do not hold a database transaction open across a remote call. If committing data and publishing a message must stay consistent, persist an outbox record in the same transaction and publish it asynchronously. Expect duplicate publication and make consumers idempotent. For a multi-step process across owners, use explicit state transitions, a saga or workflow coordinator, deadlines, compensation, reconciliation, and user-visible pending/failure outcomes. These patterns do not provide a global atomic rollback.

## Resilience patterns

Use deadlines on remote calls, bounded retries only for transient failures that are safe to repeat, exponential backoff with jitter, and a single retrying layer where possible. Add concurrency limits, bulkheads, circuit breakers, and load shedding when a named failure mode warrants each control. Define queue limits, visibility/lease behavior, poison-message handling, dead-letter review, replay authorization, and shutdown behavior. A retry without idempotency can duplicate side effects; a timeout does not prove the remote operation failed.

## Anti-patterns

- Service-per-table, distributed monoliths, and shared writable databases that hide cross-team coupling.
- One interface, repository, base class, or plugin hook for every implementation “just in case.”
- Synchronous call chains with no end-to-end deadline or fallback policy.
- Unbounded queues or automatic retries that amplify overload.
- Event sourcing as a substitute for audit controls, backups, or a clear domain requirement.
- A design pattern used as evidence that security, reliability, or performance properties have been met.

## AI agent instructions

State the behavior or failure the pattern addresses, why a simpler alternative is insufficient, and how the pattern will be verified and operated. Preserve existing project patterns unless they create a demonstrated risk or block a requirement. Do not add a service, database, broker, framework, or dependency solely to demonstrate a pattern.

## Verification checklist

- [ ] The pattern addresses a named requirement, invariant, or failure mode.
- [ ] A simpler viable option and relevant alternatives were considered.
- [ ] Ownership, contract, state, consistency, and failure behavior are explicit.
- [ ] Security boundaries and least privilege are included where data or authority crosses a boundary.
- [ ] Capacity, operation, migration, testing, and rollback costs have an owner.

## References

- [Azure cloud design patterns](https://learn.microsoft.com/en-us/azure/architecture/patterns), including [Saga](https://learn.microsoft.com/en-us/azure/architecture/reference-architectures/saga/saga), [Anti-Corruption Layer](https://learn.microsoft.com/en-us/azure/architecture/patterns/anti-corruption-layer), and [Transactional Outbox](https://learn.microsoft.com/en-us/azure/architecture/databases/guide/transactional-outbox-cosmos).
- [AWS Well-Architected Framework](https://docs.aws.amazon.com/wellarchitected/latest/framework/) and [Google SRE: Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/).
- [AWS Builders’ Library: Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/).

## Last reviewed

2026-12-06
