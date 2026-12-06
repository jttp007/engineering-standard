---
id: technology.database.postgresql
status: draft
owner: Data Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# PostgreSQL

## Version context

Pin a supported major version and read its release notes. PostgreSQL major versions have defined support windows; verify current lifecycle and extension compatibility before upgrades.

## Architecture and structure

Use schemas and roles to express ownership where useful. Model relational invariants with constraints, foreign keys, and transactions. Use JSONB for flexible document attributes with known access patterns, not as a substitute for all relational modeling.

## Conventions and dependencies

Version migrations and drivers; define connection and migration roles separately. Use parameterized statements and explicit transaction boundaries. Review extensions as privileged dependencies.

## Security and testing

Require authenticated encrypted transport where network threat warrants; use SCRAM or approved identity integration, least-privilege roles, row-level security only with tested policy semantics, and protected backups. Test grants, migrations, constraints, isolation, and restore.

## Performance and deployment

Use EXPLAIN (ANALYZE, BUFFERS) safely on representative workloads; beware ANALYZE executes the statement. Monitor locks, vacuum, bloat, replication lag, and pool saturation. Capacity plan shared_buffers, work_mem, WAL, connections, and replicas from workload; avoid copying generic tunables.

## Anti-patterns and production readiness

Avoid superuser application roles, unbounded connections, long transactions, speculative indexes, and migrations that rewrite large tables without lock/replication planning. Verify backup restore, failover, upgrade, monitoring, and recovery objectives.

## References

- PostgreSQL documentation: https://www.postgresql.org/docs/current/
- PostgreSQL versioning policy: https://www.postgresql.org/support/versioning/

## Last reviewed

2026-12-05
