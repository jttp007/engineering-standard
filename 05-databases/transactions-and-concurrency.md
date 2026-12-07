---
id: data.transactions-and-concurrency
status: draft
owner: Data Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Transactions, isolation, and concurrency control

## Objective

Keep invariants true when many requests, workers, and retries touch the same data at the same time, using the guarantees the chosen engine actually provides.

## Scope

Covers ACID properties, isolation levels and their anomalies per engine, locking, optimistic concurrency, deadlocks, and retries. Application-side transaction ownership, Unit of Work, pooling, and the outbox pattern are in [backend data integration](../04-backend/data-integration.md). Cross-service consistency (sagas, idempotent consumers) is in [distributed systems](../01-architecture/distributed-systems.md).

## Engineering principles

- **Name the invariant first.** "Stock never goes below zero", "at least one doctor is on call", "an invoice number is used once". The invariant decides the mechanism.
- **Isolation names are not portable.** `REPEATABLE READ` in PostgreSQL and in MySQL are different guarantees. Read the engine's documentation for the version you run.
- **Prefer mechanisms the database enforces** (constraints, atomic statements) over mechanisms that depend on every code path cooperating.

## ACID in practice

| Property | What it gives you | What it does not give you |
| --- | --- | --- |
| Atomicity | All statements in a transaction commit or none do. | Atomicity across two databases, or a database and a message broker. |
| Consistency | Declared constraints hold at commit. | Rules you did not declare. |
| Isolation | Concurrent transactions are protected from a defined set of anomalies. | Protection from anomalies your level permits. |
| Durability | A committed transaction survives a crash, given the configured fsync and replication settings. | Survival of a lost disk without replicas or backups; durability is weaker if `fsync`, `synchronous_commit`, or `innodb_flush_log_at_trx_commit` are relaxed. |

## Anomalies and engine behavior

| Anomaly | Example | Prevented by |
| --- | --- | --- |
| Dirty read | Reading another transaction's uncommitted write. | Every level in PostgreSQL. `READ COMMITTED` and above in MySQL. |
| Lost update | Two transactions read `qty = 10`, both write `9`. | An atomic `UPDATE ... SET qty = qty - 1`, `SELECT ... FOR UPDATE`, or an optimistic version check. PostgreSQL `REPEATABLE READ` aborts the second writer. MySQL `REPEATABLE READ` does **not** detect it for plain reads. |
| Non-repeatable read and phantom | A re-run query sees new or changed rows. | Snapshot levels: PostgreSQL `REPEATABLE READ`, MySQL consistent (non-locking) reads in `REPEATABLE READ`. |
| Write skew | Two transactions each check "two doctors on call", each takes a different doctor off call; zero remain. | PostgreSQL `SERIALIZABLE` (one transaction fails with SQLSTATE `40001`). Otherwise, lock the rows the check reads (`FOR UPDATE`), or turn the rule into a constraint. |

Engine defaults, verified in the [executable examples](../examples/database-engines/README.md):

- **PostgreSQL 19**: default `READ COMMITTED`. `REPEATABLE READ` is snapshot isolation and still permits write skew; `SERIALIZABLE` uses serializable snapshot isolation and aborts one of the conflicting transactions.
- **MySQL 9.7 (InnoDB)**: default `REPEATABLE READ`. Plain `SELECT` reads a snapshot; locking reads (`FOR UPDATE`, `FOR SHARE`) and `UPDATE`/`DELETE` read the latest committed row and take next-key locks, so a transaction can see different data in a locking and a non-locking read.
- **SQLite**: one writer at a time per database file, so write transactions are serialized. In WAL mode readers see a stable snapshot while the writer works. Use `BEGIN IMMEDIATE` for a read-then-write transaction so the write lock is taken up front.
- **MongoDB 9.0**: single-document writes are atomic. Multi-document transactions require a replica set or sharded cluster and use snapshot read concern; set write concern `majority` for durability across failover.

## Requirements

- Every operation that changes more than one row or document to keep an invariant MUST run in one transaction (or one atomic document update), owned by one application operation.
- Keep transactions short. MUST NOT hold a transaction open across a network call, a user interaction, or a queue wait.
- Choose a concurrency mechanism per invariant, in this order of preference:
  1. A **constraint** (unique, check, foreign key, exclusion) when the rule can be declared.
  2. A **single atomic statement** (`UPDATE stock SET qty = qty - 1 WHERE sku = $1 AND qty >= 1`), checking the affected row count.
  3. **Optimistic concurrency**: read a `version` column, write with `WHERE id = $1 AND version = $2`, and treat zero affected rows as a conflict to report or retry from the read. Use for user edits and low-contention updates.
  4. **Pessimistic locking**: `SELECT ... FOR UPDATE` on the rows the decision depends on. Use for high-contention counters or when the check reads several rows.
  5. **`SERIALIZABLE` isolation** (PostgreSQL) for complex multi-row rules, with mandatory retry handling.
- A transaction that fails with a serialization failure (`40001`) or deadlock (`40P01` in PostgreSQL, error 1213 in MySQL) MUST be retried **as a whole**, from a new transaction, with a bounded attempt count and jittered backoff. Do not retry only the failing statement.
- Do not retry constraint violations, authorization failures, or optimistic conflicts automatically; they mean the request must change.
- Treat a lost connection during `COMMIT` as an unknown outcome. Make the operation idempotent (an idempotency key with a unique constraint) or check the result before retrying.
- Set `lock_timeout` (PostgreSQL) or `innodb_lock_wait_timeout` (MySQL) and a statement timeout for request paths, so a blocked transaction fails fast rather than piling up connections.

## Recommended practices

- Acquire row locks in a consistent order (for example by primary key) to reduce deadlocks.
- Use `SELECT ... FOR UPDATE SKIP LOCKED` for work-queue tables so workers do not block on each other. See [background processing](../04-backend/background-processing.md).
- Use advisory locks (PostgreSQL) only for coordinating application jobs, scoped to a transaction where possible, and never as a substitute for a constraint.
- Emit metrics for transaction duration, lock waits, deadlocks, and serialization retries.

## Implementation examples

Atomic decrement with an explicit result check (PostgreSQL; `%s` placeholders are bound by the driver):

```sql
UPDATE stock
SET qty = qty - %s, version = version + 1
WHERE sku = %s AND qty >= %s
RETURNING qty;
-- No row returned: insufficient stock (or unknown SKU). Report it; do not retry blindly.
```

Whole-transaction retry for serialization failures (Python, psycopg 3):

```python
import random
import time

from psycopg import errors

RETRYABLE = (errors.SerializationFailure, errors.DeadlockDetected)


def run_serializable(pool, work, attempts: int = 5):
    for attempt in range(1, attempts + 1):
        with pool.connection() as conn:
            try:
                with conn.transaction():
                    conn.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
                    return work(conn)  # every read and write happens inside this call
            except RETRYABLE:
                if attempt == attempts:
                    raise
        time.sleep(min(0.05 * 2 ** attempt, 1.0) * random.uniform(0.5, 1.0))
```

The examples suite demonstrates the lost update under `READ COMMITTED`, its two fixes, and write skew permitted by `REPEATABLE READ` and blocked by `SERIALIZABLE` (`tests/test_postgresql.py`), plus `SELECT ... FOR UPDATE` in MySQL (`tests/test_mysql.py`).

## Anti-patterns

- Read-modify-write in application code (`qty = read(); write(qty - 1)`) without a lock, version check, or atomic statement.
- Raising the isolation level globally "to be safe" without handling `40001` retries.
- Catching a serialization or deadlock error and continuing in the same transaction.
- Long transactions that wrap HTTP calls, file uploads, or batch loops.
- Distributed transactions across services assumed to be atomic without a configured two-phase commit coordinator.

## Security considerations

- Authorization checks and the writes they protect MUST happen against the same consistent state. Check ownership in the same statement (`WHERE id = $1 AND tenant_id = $2`) or in the same transaction under a lock, so time-of-check/time-of-use races cannot be exploited.
- Idempotency keys and one-time tokens MUST be enforced with a unique constraint, not a read-then-insert check.

## Performance considerations

Higher isolation and pessimistic locks reduce throughput under contention. Measure lock waits and retry rates before and after a change. Hot rows (a global counter) are a design problem: shard the counter, aggregate asynchronously, or reconsider the invariant.

## Testing requirements

- Write a concurrency test for every changed invariant: two or more real connections, a barrier or deliberate interleaving, and an assertion on the final state. A single-connection unit test cannot reproduce these anomalies.
- Test the retry path by forcing a serialization failure or deadlock, and test that the retry limit surfaces an error.
- Run these tests on the production engine and major version.

## AI agent instructions

State the invariant and the engine's default isolation level before writing transactional code. Prefer a constraint or atomic statement. If you add `SERIALIZABLE` or `FOR UPDATE`, add the retry or lock-timeout handling and a concurrency test in the same change. Never claim a race is fixed without a test that reproduces it.

## Verification checklist

- [ ] Each invariant has a named mechanism (constraint, atomic statement, optimistic version, lock, or serializable).
- [ ] Retries cover the whole transaction, are bounded, and are limited to retryable errors.
- [ ] Lock and statement timeouts are set for request paths.
- [ ] A multi-connection test reproduces the race and passes with the fix.

## References

- PostgreSQL 19 documentation, [Transaction isolation](https://www.postgresql.org/docs/current/transaction-iso.html) and [Explicit locking](https://www.postgresql.org/docs/current/explicit-locking.html); checked 2026-12-07.
- MySQL 9.7 Reference Manual, [Transaction isolation levels](https://dev.mysql.com/doc/refman/9.7/en/innodb-transaction-isolation-levels.html) and [Locking reads](https://dev.mysql.com/doc/refman/9.7/en/innodb-locking-reads.html); checked 2026-12-07.
- SQLite, [Isolation in SQLite](https://www.sqlite.org/isolation.html) and [Write-ahead logging](https://www.sqlite.org/wal.html); checked 2026-12-07.
- MongoDB manual, [Transactions](https://www.mongodb.com/docs/manual/core/transactions/) and [Read and write concern](https://www.mongodb.com/docs/manual/reference/write-concern/); checked 2026-12-07.
- Berenson et al., [A Critique of ANSI SQL Isolation Levels](https://www.microsoft.com/en-us/research/publication/a-critique-of-ansi-sql-isolation-levels/), 1995.
- Executable evidence: [database engine examples](../examples/database-engines/README.md).

## Last reviewed

2026-12-07
