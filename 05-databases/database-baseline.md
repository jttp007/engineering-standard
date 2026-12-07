---
id: data.database-baseline
status: draft
owner: Data Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Database engineering baseline

## Objective

Protect data integrity, confidentiality, performance, and recoverability across storage engines. This page is the entry point for data work: it states the rules that apply to every database task and routes to the focused standards.

## Scope

Applies to relational, document, embedded, and key-value stores used by applications. Application transaction ownership and outbox patterns are in [backend data integration](../04-backend/data-integration.md). Engine specifics are in the [technology guides](../14-technology-standards/README.md).

## Which standard to read

| Task | Read |
| --- | --- |
| Designing tables, collections, keys, constraints | [Data modeling and integrity](data-modeling-and-integrity.md) |
| Concurrent updates, isolation levels, locking, retries | [Transactions and concurrency](transactions-and-concurrency.md) |
| Slow queries, indexes, pagination, connection pools | [Indexing and query performance](indexing-and-query-performance.md) |
| Any schema change or backfill | [Migrations and schema evolution](migrations-and-schema-evolution.md) |
| Replicas, failover, partitioning, sharding | [Replication, partitioning, and sharding](replication-partitioning-and-sharding.md) |
| Backups, restore tests, retention, deletion | [Backup, recovery, and retention](backup-recovery-and-retention.md) |
| Caches, Redis, rate limits, locks | [Caching and Redis](caching-and-redis.md) |
| Engine choice and engine-specific rules | [PostgreSQL](../14-technology-standards/databases/postgresql.md), [MySQL](../14-technology-standards/databases/mysql.md), [SQLite](../14-technology-standards/databases/sqlite.md), [MongoDB](../14-technology-standards/databases/mongodb.md), [Redis](../14-technology-standards/databases/redis.md) |

## Requirements for every database change

- Name the data owner and the invariants the change must keep. Encode invariants as database constraints where the engine supports them.
- Use parameterized queries for every value. Build identifiers only from an allowlist.
- Make schema changes through versioned, reviewed migrations that are compatible with the running application version.
- Know the engine's isolation and durability behavior for the version in use; do not assume names mean the same thing across engines.
- Bound every request-path query (limit and timeout) and every connection pool.
- Have a tested restore path before destructive changes.
- Run integration tests against the same engine and major version as production.

## Engine selection

Default to the engine the project already runs. Add a new engine only with an ADR that compares it with the existing one on access patterns, consistency, operations, backup, security, and cost.

| Engine | Good default for | Watch out for |
| --- | --- | --- |
| PostgreSQL | General-purpose transactional systems, rich constraints, JSONB for flexible attributes, row-level security | Connection count (process per connection), vacuum, lock-taking DDL |
| MySQL (InnoDB) | Transactional web workloads, existing MySQL estates, managed services | Collation and SQL mode defaults, `REPEATABLE READ` lost updates on plain reads, online DDL limits |
| SQLite | Embedded, local-first, edge, tests, single-node services with modest write concurrency | One writer at a time, per-connection settings, no network access model |
| MongoDB | Aggregates read and written as bounded documents, flexible schemas with validators | Operator injection, unbounded arrays, transactions requiring a replica set |
| Redis | Caching, rate limits, ephemeral coordination, streams | Eviction and persistence trade-offs; not a primary store by default |

## Security

Use separate least-privilege application, migration, read-only/reporting, and administrative identities where the engine supports them. Do not let the application use a database superuser. Parameterize all values; allowlist identifiers that cannot be bound. Restrict network access and require authenticated, encrypted transport for remote databases under the approved TLS profile.

Treat database, journal/WAL, replicas, exports, snapshots, backups, and query/slow-query logs as data copies with classification, access, encryption, retention, recovery, and deletion controls. Encrypt at rest where threat, provider/shared-responsibility model, or policy requires it; protect and rotate keys separately. Encryption does not prevent a privileged live application or database identity from reading plaintext.

Enforce tenant ownership in application queries and consider engine row-level security as defense in depth. Set and clear tenant/session variables safely on pooled connections (in PostgreSQL, `set_config(..., true)` scopes the value to the transaction); test connection reuse and background access. Never rely on an untrusted request-supplied tenant selector. Check authorization before materializing, joining, counting, exporting, or caching tenant data. Include tenant identity in cache keys and partitioning decisions.

Use constraints and transactions to protect security invariants; log privileged schema, permission, export, and access-policy changes to an access-controlled audit destination. Avoid logging full rows, credentials, or sensitive bind parameters. Define retention, legal hold, and secure deletion per data class. Logical delete is not erasure: replicas, backups, WAL, snapshots, and external copies expire according to an explicit lifecycle. Verify deletion at each copy and document the residual retention window.

Backups must be encrypted and access-controlled, isolated from ordinary application credentials, protected against deletion/tampering, and tested for restore into a clean environment. Define RPO/RTO, key recovery dependency, and post-restore patch/access validation. Do not claim secure deletion from SSD, managed cloud, or immutable backup without the storage provider's documented mechanism and evidence.

The [executable examples](../examples/database-engines/README.md) verify several of these controls: a PostgreSQL row-level security policy that fails closed and rejects cross-tenant writes, application roles that cannot run DDL in PostgreSQL and MySQL, a MongoDB custom role without drop rights, and a Redis ACL user confined to a key prefix.

## AI agent instructions

Inspect the existing engine, version, schema, data volume, migrations, constraints, and restore process before changing data code. Route to the focused standard for the task. Never run destructive or production migrations without explicit authorization and a verified backup. Report which engine and version your checks ran against.

## Verification checklist

- [ ] The focused standards for the task were applied.
- [ ] Constraints, parameterization, and least-privilege identities are in place.
- [ ] Integration tests ran on the production engine and major version.
- [ ] Restore path verified before any destructive step.

## References

- PostgreSQL documentation: https://www.postgresql.org/docs/current/
- MySQL 9.7 Reference Manual: https://dev.mysql.com/doc/refman/9.7/en/
- SQLite documentation: https://www.sqlite.org/docs.html
- MongoDB manual: https://www.mongodb.com/docs/manual/
- Redis documentation: https://redis.io/docs/latest/
- [OWASP Database Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Database_Security_Cheat_Sheet.html) and [NIST SP 800-57 Part 1 Rev. 5](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final); reviewed 2026-12-05.
- [Security baseline](../06-security/security-baseline.md) and [secrets management](../06-security/secrets-management.md).

## Last reviewed

2026-12-07
