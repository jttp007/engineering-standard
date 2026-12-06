---
id: technology.database.mysql
status: draft
owner: Data Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# MySQL

## Version context

Declare the product and supported MySQL major/minor line; MySQL Community, Enterprise, and compatible forks can differ. Check official lifecycle, release notes, and managed-service behavior.

## Architecture and structure

Prefer InnoDB for transactional workloads unless a documented requirement dictates another engine. Define charset, collation, SQL mode, timezone, and primary key strategy explicitly across environments.

## Conventions and dependencies

Use versioned migrations, parameterized driver APIs, bounded connection pools, and separate application/migration privileges. Review plugins, connectors, and replication topology as dependencies.

## Security and testing

Use TLS for remote links, scoped users, strong credential rotation, and encrypted/protected backups. Test isolation, foreign keys, collation edge cases, migration locking, failover, and restore.

## Performance and deployment

Inspect EXPLAIN plans and InnoDB metrics on representative data. Monitor lock waits, buffer pool hit behavior, replication lag, slow queries, and connection saturation. Online DDL behavior varies by change and version; verify actual lock impact.

## Anti-patterns and production readiness

Avoid broad grants, implicit coercion, relying on default SQL mode, oversized transactions, and assuming DDL is non-blocking. Verify version compatibility, replication recovery, backup restore, charset, and failover.

## References

- MySQL reference manual: https://dev.mysql.com/doc/
- MySQL lifecycle: https://www.mysql.com/support/eol-notice.html

## Last reviewed

2026-12-05
