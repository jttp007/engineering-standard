---
id: technology.database.postgresql
status: draft
owner: Data Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# PostgreSQL

## Version context

- Supported majors on 2026-12-07: 19 (released 2026-11-19, supported to November 2031), 18, 17, 16, and 15 (end of life November 2027). Each major is supported for five years; minor releases ship at least quarterly. Run the latest minor of a supported major.
- New projects SHOULD start on the newest major their platform, extensions, and managed service support (19 or 18). Plan major upgrades before end of life; test extensions and client drivers first.
- Examples on this page were run against PostgreSQL 19.0 (Docker image `postgres:19`) with psycopg 3.3.9.

## Recommended architecture

- Use PostgreSQL as the default system of record for transactional applications. One database with one schema per bounded context is usually enough; see [data modeling](../../05-databases/data-modeling-and-integrity.md).
- Use `jsonb` for genuinely variable attributes; promote fields to columns once they are filtered, joined, or constrained.
- Add an external pooler (PgBouncer or the managed equivalent) when connections from all clients would exceed what the server handles well. Use transaction-scoped settings with it.
- Prefer managed high availability (or Patroni with fencing) over hand-built failover. See [replication](../../05-databases/replication-partitioning-and-sharding.md).

## Project structure

- Keep migrations in one ordered directory owned by the migration tool. Keep roles, grants, and row-level security policies in migrations too, so they are reviewed and reproducible.
- Separate schema migrations from data backfill jobs.

## Coding conventions

- Identifiers in `snake_case`, unquoted. Name constraints and indexes explicitly (`invoice_customer_fk`, `invoice_tenant_created_idx`).
- Use `bigint GENERATED ALWAYS AS IDENTITY` for surrogate keys (or UUIDv7 via `uuidv7()`, available since PostgreSQL 18, when IDs are generated outside the database). Use `timestamptz` for instants, `numeric` or integer minor units for money, `text` with `CHECK` for bounded strings.
- Bind every value with the driver's parameters. Build identifiers with a safe API (psycopg `sql.Identifier`), never string formatting.
- Return written values with `RETURNING` rather than re-reading.

## Dependency management

- Pin the server major and driver versions. Treat extensions as privileged dependencies: review, pin, and confirm availability on your managed service before relying on them.
- Track the PostgreSQL release notes and security announcements for the majors you run.

## Security requirements

- Separate roles: owner (migrations), application (DML only on needed tables), read-only (reporting), and admin. The application role MUST NOT own tables or have `CREATEROLE`, `CREATEDB`, or superuser.
- Use SCRAM-SHA-256 password authentication or the platform's IAM authentication; require TLS for non-local connections (`hostssl` in `pg_hba.conf`, `sslmode=verify-full` in clients).
- Row-level security is defense in depth for tenant isolation: enable it, write policies with both `USING` and `WITH CHECK`, set the tenant per transaction with `set_config('app.tenant_id', $1, true)`, and remember that table owners bypass policies unless `FORCE ROW LEVEL SECURITY` is set. Test that a missing tenant setting returns no rows.
- Revoke `CREATE` on the `public` schema from application roles where it is still granted by older setups.
- Restrict `SECURITY DEFINER` functions and set their `search_path` explicitly.

## Testing strategy

- Run integration tests against a real PostgreSQL of the production major (container or ephemeral managed instance); create a fresh database per test or wrap each test in a rolled-back transaction.
- Test constraints, RLS negative cases, grants, concurrency anomalies, migrations from the previous release's schema, and a backup-restore round trip.

## Performance considerations

- Use `EXPLAIN (ANALYZE, BUFFERS)` on representative data; it executes the statement, so roll back data-changing statements. Enable `pg_stat_statements`.
- Index foreign keys that are filtered or joined; PostgreSQL does not do it automatically.
- Monitor autovacuum, table and index bloat, long-running transactions (they block vacuum), lock waits, replication lag, and connection counts.
- Tune memory settings (`shared_buffers`, `work_mem`, `maintenance_work_mem`) from measured workload, not copied values. `work_mem` applies per sort or hash operation, per connection.

## Deployment standards

- Apply migrations as a deploy step with `lock_timeout` set; use `CREATE INDEX CONCURRENTLY` and `NOT VALID` plus `VALIDATE` for constraints on large tables. See [migrations](../../05-databases/migrations-and-schema-evolution.md).
- Enable continuous WAL archiving or managed PITR, and test restores on schedule. See [backup and recovery](../../05-databases/backup-recovery-and-retention.md).
- Major upgrades: rehearse with `pg_upgrade` or logical replication on a copy, check extension compatibility, run `ANALYZE` afterwards.

## Common anti-patterns

- The application connecting as `postgres` or as the table owner.
- Idle-in-transaction sessions and long transactions holding back vacuum.
- `CREATE INDEX` without `CONCURRENTLY` on large live tables; DDL without `lock_timeout`.
- Session-level `SET` for tenant context behind a transaction-mode pooler.
- Thousands of direct connections from autoscaled services without a pooler.

## Production readiness checklist

- [ ] Supported major and latest minor; upgrade date planned before end of life.
- [ ] Separate owner, application, read-only, and admin roles; application role has no DDL.
- [ ] TLS required for remote connections; SCRAM or IAM authentication.
- [ ] RLS policies (if used) tested for cross-tenant reads, writes, and missing context.
- [ ] `pg_stat_statements`, lock, vacuum, lag, and connection monitoring with alerts.
- [ ] Statement and lock timeouts set for application roles.
- [ ] WAL archiving or managed PITR enabled; restore tested within the period.
- [ ] Failover tested with application reconnection.

## Implementation examples

Least-privilege roles and a tenant isolation policy (verified in `tests/test_postgresql.py`):

```sql
CREATE ROLE app_runtime LOGIN;            -- password or IAM auth set outside migrations
GRANT SELECT, INSERT ON note TO app_runtime;

ALTER TABLE note ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON note
  USING      (tenant_id = current_setting('app.tenant_id', true))
  WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
```

Per request, inside the transaction:

```python
with conn.transaction():
    conn.execute("SELECT set_config('app.tenant_id', %s, true)", (tenant_id,))
    rows = conn.execute("SELECT id, body FROM note ORDER BY id LIMIT %s", (50,)).fetchall()
```

The [examples suite](../../examples/database-engines/README.md) also shows lost updates and their fixes, write skew under `REPEATABLE READ` versus `SERIALIZABLE`, online index and constraint creation, and a `pg_dump`/`pg_restore` round trip.

## References

- [PostgreSQL versioning policy](https://www.postgresql.org/support/versioning/); checked 2026-12-07.
- [PostgreSQL 19 documentation](https://www.postgresql.org/docs/current/): [Row security policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html), [Client authentication](https://www.postgresql.org/docs/current/client-authentication.html), [Routine vacuuming](https://www.postgresql.org/docs/current/routine-vacuuming.html); checked 2026-12-07.
- [psycopg 3 documentation](https://www.psycopg.org/psycopg3/docs/).
- [OWASP Database Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Database_Security_Cheat_Sheet.html).

## Last reviewed

2026-12-07
