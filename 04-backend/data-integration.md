---
id: backend.data-integration
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Backend data integration

## Objective

Keep application state changes correct under concurrency, failure, and service boundaries.

## Scope

Applies to application and database transactions and to database-to-message integration. Engine-specific guarantees (isolation levels, locking, deadlock codes) belong in [transactions and concurrency](../05-databases/transactions-and-concurrency.md) and the [database baseline](../05-databases/database-baseline.md). Distributed consistency and delivery choices are covered by [distributed systems](../01-architecture/distributed-systems.md); asynchronous consumers, leases, and retries are covered by [background processing](background-processing.md).

## Current context (checked 2026-12-07)

- **Dual writes are the failure the outbox exists for.** AWS Prescriptive Guidance describes both directions: if the database update succeeds and the notification fails, downstream services never learn of the change; if the notification is sent and the update fails, they act on data that does not exist. Its rule: do not send an event if the transaction rolled back.
- **The relay publishes at least once.** Chris Richardson's transactional outbox pattern (microservices.io) notes that the message relay "might publish a message more than once", for example when it crashes after publishing but before recording that it did, so consumers must be idempotent, typically by tracking the ids of processed messages. Both sources require events to be published in the order the service wrote them. The relay either polls the outbox table or tails the database's transaction log (change data capture).
- **Two-phase commit is rarely available.** The pattern exists because the database and the broker usually cannot share a transaction, and coupling a service to a distributed transaction manager is often undesirable.
- **Engines differ.** PostgreSQL 19 (current since 19 November 2026) defaults to `READ COMMITTED` and its `REPEATABLE READ` still permits write skew; SQLite has one writer at a time. Details and sources are in [transactions and concurrency](../05-databases/transactions-and-concurrency.md).

## Engineering principles

- **One owner per invariant.** The application operation that knows the rule owns the transaction; adapters execute statements inside it.
- **Commit together or not at all.** State that must agree (an order and its event, a job's effect and its completion) is written in one transaction.
- **Uncertain is not failed.** A commit or publish that timed out may have succeeded; recover with idempotency and lookups, not blind retries.
- **Duplicates are expected at every hop.** Producers resend, relays republish, brokers redeliver; the consumer makes the second copy harmless.

## Requirements

### Transaction boundaries and Unit of Work

- Define a transaction around the smallest state change that must commit or roll back atomically within one data owner. Keep remote calls, user interaction, and unbounded computation outside database transactions.
- Place transaction ownership in the application operation that knows the invariant. Repositories and adapters may execute statements, but MUST NOT begin independent nested transactions that make commit and rollback behavior unclear.
- A Unit of Work is useful when one operation coordinates multiple repositories against one transaction. Use the database or framework's transaction context when it already provides a clear unit. Do not add a custom abstraction that obscures isolation, resource lifetime, or commit failures.
- Roll back on every exit path, including cancellation and interrupts, not only on ordinary exceptions.
- Never claim a transaction spans separate databases, or a database and a broker, unless the deployed technology actually provides and has configured that guarantee. Use an outbox, a saga, or explicit reconciliation for cross-boundary workflows.
- Treat a commit or connection error as an ambiguous outcome when the caller cannot know whether the server committed. Provide idempotency, a queryable operation state, or reconciliation before retrying a non-idempotent effect.

### Isolation and concurrent updates

- Select isolation based on the invariant and the engine's documented behavior. Do not assume identical isolation names provide identical guarantees across engines. Review phantom, write-skew, and lost-update risks for concurrent workflows.
- Enforce uniqueness and simple invariants with database constraints where possible. Use optimistic concurrency (a version column, ETag or conditional write, or compare-and-swap) when conflicts are uncommon and detectability matters. Use row or pessimistic locks only for invariants that require serialization and after assessing contention and deadlock risk.
- An optimistic update MUST compare the version observed by the caller and report a conflict if no row matched. It MUST NOT silently overwrite a newer state.
- Keep transactions short, access rows in a consistent order when practical, and avoid waiting for remote work while holding locks. On an embedded single-writer engine such as SQLite, start read-then-write transactions with `BEGIN IMMEDIATE`.

### Connections and resource ownership

- Use a maintained connection pool for shared service workloads unless the driver or runtime has an equivalent bounded reusable connection manager. Set the pool maximum, acquisition timeout, idle and lifetime policy, and leak detection according to database capacity and deployment replicas.
- Calculate the possible aggregate connections across replicas, workers, migrations, and admin tools. A pool limit per process is not a global limit. Leave capacity for failover, maintenance, and other consumers.
- Acquire a connection or transaction late and release it in a guaranteed cleanup path. Do not share a non-thread-safe connection or transaction across concurrent requests or threads.
- Define behavior when the pool is exhausted: a bounded wait followed by a safe overload response or failed job, not unbounded task accumulation.

### Outbox, inbox, and retry

- When a committed database change must produce a message, write the domain state and an outbox record in the same transaction. Do not publish directly after commit (a dual write).
- The relay MUST publish in outbox order, stop at the first failure rather than skip ahead, and mark an event published only after the broker durably accepted it. Run one relay per outbox, or claim rows with a lease, so relays do not race.
- Consumers MUST be idempotent. Record each processed event id in an inbox table in the same transaction as the effect, or use a natural idempotent write (an upsert keyed by the event). Keep inbox rows at least as long as the broker can redeliver or replay.
- Include event identity, schema and version, tenant and security scope, creation time, and the minimum required payload. Do not copy secrets or unnecessary personal data into events. Define retention, replay, ordering, and schema compatibility.
- Prune only published outbox rows older than the replay window; never delete unpublished rows. Alert on the age of the oldest unpublished row.
- Treat deadlocks and serialization aborts as retryable only when the database identifies the transaction as aborted and the complete operation is safe to replay. Retry the full transaction from a fresh transaction with bounded attempts and jitter; do not retry only the failed statement inside a transaction whose state is unknown.
- Distinguish database constraint and business conflicts from transient transport or capacity failures. Do not retry validation, authorization, uniqueness, or optimistic-concurrency conflicts without changing the operation.

## Recommended practices

- Expose a transaction boundary through a context manager, transaction callback, or Unit of Work object that has one clear owner and deterministic cleanup.
- Enqueue background jobs in the same transaction as the change that requires them when the queue lives in the same database.
- Prefer change data capture from the database log when outbox volume makes polling expensive; keep the outbox table as the contract either way.
- Record safe transaction duration, pool wait, retry and deadlock counts, and outbox age and failure signals. Avoid metric labels containing raw tenant, user, or resource ids.
- Use migrations that are safe during rolling deploys: additive (expand), deploy compatible readers and writers, migrate data, then contract after old versions are gone.

## Implementation examples

The tested [background-job examples](../examples/background-jobs/README.md) include an outbox, a relay, and an idempotent consumer on SQLite. The order and its event commit in one `BEGIN IMMEDIATE` transaction:

```python
with transaction(db):
    db.execute("INSERT INTO orders (id, total_cents) VALUES (?, ?)", (order_id, total_cents))
    db.execute(
        "INSERT INTO outbox (event_id, topic, payload, created_at) VALUES (?, ?, ?, ?)",
        (event.event_id, event.topic, json.dumps(event.payload, sort_keys=True), now),
    )
```

The relay marks each event only after `publish` returns, so a lost acknowledgement publishes it again; the consumer's inbox insert and its effect share a transaction, so the duplicate changes nothing:

```python
with transaction(db):
    cursor = db.execute(
        "INSERT OR IGNORE INTO inbox (event_id, processed_at) VALUES (?, ?)",
        (event.event_id, now),
    )
    if cursor.rowcount == 0:
        return False            # already applied
    db.execute(
        "INSERT INTO revenue (day, total_cents) VALUES (?, ?)"
        " ON CONFLICT (day) DO UPDATE SET total_cents = total_cents + excluded.total_cents",
        (event.payload["day"], event.payload["total_cents"]),
    )
```

The tests show the dual write losing the event when the broker is down, the relay keeping order across failures, and a broker that rejects or loses acknowledgements for about 30 % of events still producing the correct totals over five random seeds.

## Anti-patterns

- Committing the database change and then publishing the event, or publishing and then committing.
- Marking an outbox row published before the broker accepted it (at-most-once delivery disguised as reliability).
- Consumers that apply an effect and record the event id in separate transactions, or keep deduplication state for less time than the replay window.
- Repositories that open their own transactions inside a use case; transactions held open across HTTP calls.
- Retrying a single failed statement after a deadlock instead of the whole transaction.
- Per-process pool limits that, multiplied by replicas and workers, exceed the database's connection limit.
- Deleting unpublished outbox rows during cleanup.

## Security considerations

Events and outbox rows are copies of data that outlive the request: apply the same classification, minimization, and retention rules as the source tables, and do not include secrets or tokens. Carry tenant scope in the event and enforce it in the consumer. Restrict who can replay events or edit the outbox, and audit replays. Treat events from other services as untrusted input and validate their schema before applying them.

## Performance considerations

Keep transactions short and free of remote calls; contention grows with transaction duration. Index the outbox on unpublished rows (`published_at IS NULL`, ordered by id), relay in batches, and prune published rows so polling stays cheap. Size pools from the database's connection capacity divided across all replicas and workers, not from the request rate. Measure pool wait time; a growing wait usually means transactions are too long rather than the pool too small.

## Testing requirements

- Rollback after each failure point, including an interrupt, leaves no partial state.
- Constraint enforcement and optimistic-concurrency conflicts under concurrent requests.
- Deadlock and serialization retries are bounded and replay the whole transaction.
- Outbox: atomic rollback with the business change, a crash before and after publish, a lost acknowledgement, ordering across failures, duplicate delivery, replay, poison events, and old and new consumer compatibility.
- Pool exhaustion behavior and cleanup after cancellation.

## AI agent instructions

Identify the data owner and invariant before adding transaction or locking code. Verify engine semantics from its official documentation. Avoid holding locks across network calls. Add failure and concurrency tests for changed invariants. Do not claim database and broker exactly-once behavior; state the actual transaction scope, delivery semantics, duplicate handling, and reconciliation path.

## Verification checklist

- [ ] Each invariant has one transaction owner; adapters do not open their own transactions.
- [ ] No remote call runs inside a database transaction.
- [ ] Ambiguous commits are resolved by idempotency or lookup, not blind retry.
- [ ] Concurrent updates use constraints, version checks, or documented locks.
- [ ] The aggregate connection budget across replicas and workers fits the database.
- [ ] Every event is written through an outbox in the business transaction; no dual writes.
- [ ] The relay publishes in order, marks after acceptance, and does not race another relay.
- [ ] Consumers deduplicate in the same transaction as their effect, for at least the replay window.
- [ ] Outbox age and failures are monitored; pruning never removes unpublished rows.

## References

- [Pattern: Transactional outbox](https://microservices.io/patterns/data/transactional-outbox) (Chris Richardson; checked 2026-12-07)
- [AWS Prescriptive Guidance: Transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html) (checked 2026-12-07)
- [SQLite: transactions](https://www.sqlite.org/lang_transaction.html) (checked 2026-12-07)
- [gRPC: deadlines](https://grpc.io/docs/guides/deadlines/) for propagating request budgets through dependent work
- [Transactions and concurrency](../05-databases/transactions-and-concurrency.md), [database baseline](../05-databases/database-baseline.md), and [distributed systems](../01-architecture/distributed-systems.md), repository guidance

## Last reviewed

2026-12-07. Sources checked on that date. Review again when the selected database or broker changes its transaction, isolation, or delivery guarantees.
