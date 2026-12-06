---
id: architecture.pattern-selection
status: draft
owner: Architecture Maintainer
last_reviewed: 2026-12-05
next_review: 2027-12-05
---
# Architecture patterns and anti-patterns

## Objective

Choose patterns by the problem they solve and the cost they introduce.

## Pattern selection

| Pattern | Use when | Avoid or defer when |
| --- | --- | --- |
| Clean / ports-and-adapters architecture | Domain behavior must remain independent of frameworks and infrastructure, or multiple adapters are needed | A small CRUD tool gains many artificial layers and indirection |
| Domain-Driven Design and bounded contexts | Domain language, rules, and ownership differ meaningfully across business areas | The domain is simple or the team lacks access to domain experts; do not manufacture aggregates |
| Modular monolith | One deployment is operationally simpler while domain modules need explicit boundaries | Independent scaling, release ownership, or isolation has a verified requirement a single process cannot meet |
| Microservices | A bounded capability has autonomous ownership, deploy cadence, scaling, or failure isolation and the team can operate distributed systems | The service split follows technical layers, teams are too small for independent ownership, or there is no observability/automation |
| Event-driven architecture | Producers and consumers need temporal decoupling, fan-out, or durable asynchronous work | Immediate consistency is essential and queueing adds no useful boundary |
| CQRS | Read and write models have substantially different access patterns or scaling constraints | Separate models add synchronization and operational burden without evidence |
| Event sourcing | The event history itself is a core audit/domain requirement and replay, versioning, and projection operations are funded | A CRUD history table suffices or the team cannot safely evolve event schemas |
| Distributed systems patterns | Network, process, or regional failure is inherent in required deployment | Distribution is optional and local transactions are sufficient |

## Pattern implementation rules

### API-first design

For a public, partner, or independently consumed API, agree on resource/operation semantics, identity, errors, pagination, compatibility, and examples before implementation. Store the contract with the code and test that implementation conforms. For a small private interface owned by one team, a lightweight contract or code-first workflow may be cheaper; keep the boundary explicit either way.

### SOLID and modularity

Use single responsibility to keep change reasons cohesive; open/closed and dependency inversion to isolate genuinely variable behavior; interface segregation to avoid forcing unused capabilities. Substitution requires behavioral contracts, not merely compatible method signatures. Do not split every class into an interface plus implementation.

### DRY, KISS, and YAGNI

Remove duplicated knowledge when it is likely to change together. Similar syntax with different business meaning may need separate implementations. Keep the model simple and defer speculative features while preserving explicit extension seams where requirements justify them.

### Transactions and distributed consistency

Prefer local ACID transactions for invariants within one data owner. Across service boundaries, define eventual consistency, duplicate delivery, ordering, compensation, reconciliation, and user-visible pending states. Use an outbox/inbox pattern when atomic state change and event publication must remain consistent. Sagas coordinate long workflows but do not provide atomic rollback.

### Common object and integration patterns

Use Adapter to translate an external contract, Strategy to select behavior behind a stable interface, Decorator to add cross-cutting behavior while preserving a contract, and Factory to centralize non-trivial construction. Use Repository as a domain-facing persistence boundary only when it clarifies ownership or protects domain logic; avoid one generic repository per table. Patterns should reduce coupling or clarify intent without obscuring ordinary control flow.

### Resilience

Use deadlines/timeouts, bounded retries for transient and safe operations, jitter, concurrency limits, bulkheads, and circuit breakers where they address a specific dependency failure mode. Retries require idempotency or deduplication. Backpressure must bound queues and expose rejection/degradation.

## Anti-patterns

Distributed monoliths; anemic layers that merely forward calls; shared mutable domain state; service-per-table; synchronous call chains without budgets; event sourcing used as an audit checkbox; caches as an unexamined source of truth.

## AI agent instructions

Name the constraint that makes a pattern useful and its operational cost. If evidence is absent, recommend the simpler reversible baseline and identify what evidence would trigger reevaluation.

## Verification checklist

- [ ] Pattern solves a stated requirement
- [ ] Rejected alternatives and costs are understood
- [ ] Ownership, consistency, rollout, and failure semantics are explicit
- [ ] Team capability and operational burden are considered

## References

- C4 model: https://c4model.com/
- NIST SSDF: https://csrc.nist.gov/pubs/sp/800/218/final
- Microsoft architecture patterns: https://learn.microsoft.com/azure/architecture/patterns/

## Last reviewed

2026-12-05
