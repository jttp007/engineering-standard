---
id: backend.data-integration
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-06
next_review: 2027-06-06
---
# Backend data integration

## Objective

Keep application state changes correct under concurrency, failure, and service boundaries.

## Scope

Applies to application/database transactions and database-to-message integration. Engine-specific guarantees belong in [database standards](../05-databases/database-baseline.md) and technology pages. Distributed consistency and delivery choices are covered by [distributed systems](../01-architecture/distributed-systems.md); asynchronous consumers are covered by [background processing](background-processing.md).

## Requirements

### Transaction boundaries and Unit of Work

- Define a transaction around the smallest state change that must commit or roll back atomically within one data owner. Keep remote calls, user interaction, and unbounded computation outside database transactions.
- Place transaction ownership in the application operation that knows the invariant. Repositories/adapters may execute statements, but MUST NOT begin independent nested transactions that make commit/rollback behavior unclear.
- A Unit of Work is useful when one operation coordinates multiple repositories against one transaction. Use the database/framework's transaction context when it already provides a clear unit. Do not add a custom abstraction that obscures isolation, resource lifetime, or commit failures.
- Never claim a transaction spans separate databases or a database and broker unless the deployed technology actually provides and has configured that guarantee. Use an outbox/saga or explicit reconciliation for cross-boundary workflows.
- Treat a commit/connection error as an ambiguous outcome when the caller cannot know whether the server committed. Provide idempotency, a queryable operation state, or reconciliation before retrying a non-idempotent effect.

### Isolation and concurrent updates

- Select isolation based on the invariant and the engine's documented behavior. Do not assume identical isolation names provide identical guarantees across engines. Review phantom, write-skew, and lost-update risks for concurrent workflows.
- Enforce uniqueness and simple invariants with database constraints where possible. Use optimistic concurrency (version column, ETag/conditional write, or compare-and-swap) when conflicts are uncommon and detectability matters. Use row/pessimistic locks only for invariants that require serialization and after assessing contention and deadlock risk.
- An optimistic update MUST compare the version observed by the caller and report conflict if no row matched. It MUST NOT silently overwrite a newer state.
- Keep transactions short, access rows in a consistent order when practical, and avoid waiting for remote work while holding locks.

### Connections and resource ownership

- Use a maintained connection pool for shared service workloads unless the driver/runtime has an equivalent bounded reusable connection manager. Set pool maximum, acquisition timeout, idle/lifetime policy, and leak detection according to database capacity and deployment replicas.
- Calculate the possible aggregate connections across replicas, workers, migrations, and admin tools. A pool limit per process is not a global limit. Leave capacity for failover, maintenance, and other consumers.
- Acquire a connection/transaction late and release it in a guaranteed cleanup path. Do not share a non-thread-safe connection or transaction across concurrent requests.
- Define behavior when the pool is exhausted: bounded wait followed by a safe overload response/failed job, not unbounded task accumulation.

### Outbox, deadlocks, and retry

- When a committed database change must produce a message, write the domain state and an outbox record in the same transaction. A publisher may deliver more than once; consumers MUST be idempotent and mark/advance delivery state only after durable acceptance.
- Include event identity, schema/version, tenant/security scope, creation time, and the minimum required payload. Do not copy secrets or unnecessary personal data into events. Define retention, replay, ordering, and schema compatibility.
- Treat deadlocks/serialization aborts as retryable only when the database identifies the transaction as aborted and the complete operation is safe to replay. Retry the full transaction from a fresh transaction with bounded attempts and jitter; do not retry only the failed statement inside a transaction whose state is unknown.
- Distinguish database constraint/business conflicts from transient transport or capacity failures. Do not retry validation, authorization, uniqueness, or optimistic concurrency conflicts without changing the operation.

## Recommended practices

- Expose a transaction boundary through a context manager, transaction callback, or Unit of Work object that has one clear owner and deterministic cleanup.
- Record safe transaction duration, pool wait, retry/deadlock count, and outbox age/failure signals. Avoid metric labels containing raw tenant/user/resource IDs.
- Use migrations that are safe during rolling deploys: additive/expand, deploy compatible readers/writers, migrate data, then contract after old versions are gone.

## Verification checklist

- Test rollback after each failure point, constraint enforcement under concurrent requests, optimistic conflict behavior, deadlock/serialization retry bounds, pool exhaustion, and cleanup after cancellation.
- For an outbox, test atomic rollback, crash before/after publish, duplicate delivery, replay, ordering assumptions, poison event handling, and old/new consumer compatibility.
- Inspect the deployed aggregate connection budget and execute the migration against a representative engine/version before production rollout.

## AI agent instructions

Identify the data owner and invariant before adding transaction or locking code. Verify engine semantics from its official documentation. Avoid holding locks across network calls. Add failure and concurrency tests for changed invariants. Do not claim database/broker exactly-once behavior; state the actual transaction scope, delivery semantics, duplicate handling, and reconciliation path.

## References

- [Database baseline](../05-databases/database-baseline.md) and [distributed systems](../01-architecture/distributed-systems.md), repository guidance reviewed 2026-12-06.
- [gRPC deadlines and cancellation](https://grpc.io/docs/guides/deadlines/) for propagating request budgets through dependent work; reviewed 2026-12-06.
- Consult the selected database and broker's official documentation for current isolation, locking, pool, and delivery guarantees before applying this engine-neutral guidance.

## Last reviewed

2026-12-06
