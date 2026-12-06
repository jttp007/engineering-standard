---
id: data.database-baseline
status: draft
owner: Data Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Database engineering baseline

## Objective

Protect data integrity, confidentiality, performance, and recoverability across storage engines.

## Data modeling

Choose a data model for access patterns and invariants. Normalize relational data to make updates coherent; denormalize when measured read or distribution needs justify duplicated state and its reconciliation. Name ownership and source of truth. Encode critical constraints in the database where possible.

Represent money with exact decimal or integer minor units and explicit currency. Store instants with timezone-aware semantics, and distinguish instants from local calendar dates. Define null meaning and deletion/retention behavior.

## Transactions and concurrency

Know the selected engine's isolation semantics. Use transactions to protect related state; choose isolation and locks based on invariant and contention. Handle serialization failures and deadlocks with bounded retry of the entire safe transaction. Use unique constraints or optimistic version checks to prevent races.

Understand the ACID guarantees provided by the selected engine and isolation level. Choose read committed, repeatable read, snapshot, or serializable semantics according to the invariant and engine behavior; do not assume identical names imply identical semantics. Identify phantom, lost-update, and write-skew risks and test concurrency-sensitive operations.

## Query and operations

Use parameterized queries. Inspect query plans on representative data before adding indexes or changing access patterns. Index for actual predicates and ordering, accounting for write and storage cost. Bound result size and query duration. Use connection pools sized to database capacity, not application replica count alone.

Use versioned migrations and test forward and rollback strategy. For rolling deployments, use expand-migrate-contract: add compatible schema, deploy code that handles old and new shape, migrate data, then remove obsolete schema. Backups are useful only when restore is tested. Define recovery point objective and recovery time objective from business need.

Define retention, archival, deletion, and legal hold behavior. Evolve schemas additively when possible. Use replication for availability/read scale only after defining lag and consistency expectations; partition or shard only when measured data volume or write distribution requires it and ownership, routing, and recovery are designed.

## Engine selection notes

- PostgreSQL and MySQL: use relational constraints and transactions for related invariants; check engine-specific locking, replication, and JSON behavior.
- SQLite: excellent for embedded, local, and modest single-writer workloads; validate locking, write concurrency, backup, and deployment constraints before using as a shared high-write service store.
- MongoDB and other document stores: model around bounded document ownership and access patterns; avoid unbounded embedded arrays and multi-document coupling without a clear transaction strategy.
- Redis: treat persistence and eviction as explicit design choices. Cache-aside data must tolerate misses and staleness. Do not use an evictable cache as the sole durable source for critical state.

## Security

Use separate least-privilege application and migration identities. Encrypt transport and storage according to threat and compliance needs. Protect backups and replicas, restrict admin access, audit privileged operations, and set retention/deletion policies.

## AI agent instructions

Inspect existing engine, schema, data volume, migrations, constraints, and restore process. Never run destructive or production migrations without explicit authorization and recovery planning.

## References

- PostgreSQL documentation: https://www.postgresql.org/docs/current/
- MySQL documentation: https://dev.mysql.com/doc/
- SQLite documentation: https://www.sqlite.org/docs.html
- MongoDB data modeling: https://www.mongodb.com/docs/manual/data-modeling/
- Redis documentation: https://redis.io/docs/latest/

## Last reviewed

2026-12-05
