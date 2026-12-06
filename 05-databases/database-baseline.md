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

Use separate least-privilege application, migration, read-only/reporting, and administrative identities where the engine supports them. Do not let the application use a database superuser. Parameterize all values; allowlist identifiers that cannot be bound. Restrict network access and require authenticated, encrypted transport for remote databases under the approved TLS profile.

Treat database, journal/WAL, replicas, exports, snapshots, backups, and query/slow-query logs as data copies with classification, access, encryption, retention, recovery, and deletion controls. Encrypt at rest where threat, provider/shared-responsibility model, or policy requires it; protect and rotate keys separately. Encryption does not prevent a privileged live application or database identity from reading plaintext.

Enforce tenant ownership in application queries and consider engine row-level security as defense in depth. Set and clear tenant/session variables safely on pooled connections; test connection reuse and background access. Never rely on an untrusted request-supplied tenant selector. Check authorization before materializing, joining, counting, exporting, or caching tenant data. Include tenant identity in cache keys and partitioning decisions.

Use constraints and transactions to protect security invariants; log privileged schema, permission, export, and access-policy changes to an access-controlled audit destination. Avoid logging full rows, credentials, or sensitive bind parameters. Define retention, legal hold, and secure deletion per data class. Logical delete is not erasure: replicas, backups, WAL, snapshots, and external copies expire according to an explicit lifecycle. Verify deletion at each copy and document the residual retention window.

Backups must be encrypted and access-controlled, isolated from ordinary application credentials, protected against deletion/tampering, and tested for restore into a clean environment. Define RPO/RTO, key recovery dependency, and post-restore patch/access validation. Do not claim secure deletion from SSD, managed cloud, or immutable backup without the storage provider's documented mechanism and evidence.

## AI agent instructions

Inspect existing engine, schema, data volume, migrations, constraints, and restore process. Never run destructive or production migrations without explicit authorization and recovery planning.

## References

- PostgreSQL documentation: https://www.postgresql.org/docs/current/
- MySQL documentation: https://dev.mysql.com/doc/
- SQLite documentation: https://www.sqlite.org/docs.html
- MongoDB data modeling: https://www.mongodb.com/docs/manual/data-modeling/
- Redis documentation: https://redis.io/docs/latest/
- [OWASP Database Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Database_Security_Cheat_Sheet.html) and [NIST SP 800-57 Part 1 Rev. 5](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final); reviewed 2026-12-05.
- [Security baseline](../06-security/security-baseline.md) and [secrets management](../06-security/secrets-management.md).

## Last reviewed

2026-12-05
