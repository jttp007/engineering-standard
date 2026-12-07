---
id: data.indexing-and-query-performance
status: draft
owner: Data Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Indexing, query performance, and connection pooling

## Objective

Keep queries fast and predictable as data grows, by measuring plans, indexing deliberately, bounding work, and sizing connections to what the database can serve.

## Scope

Covers index design, query plan inspection, query shape, pagination, and connection pooling. System-wide capacity planning and caching strategy are in [performance baseline](../11-performance-and-scaling/performance-baseline.md) and [caching and Redis](caching-and-redis.md). Online index creation during deploys is in [migrations and schema evolution](migrations-and-schema-evolution.md).

## Engineering principles

- **Measure before indexing.** Find the slow query (slow-query log, `pg_stat_statements`, MongoDB profiler), read its plan on realistic data, then change one thing.
- **Every index has a cost.** It slows writes, uses memory and disk, and must be maintained. Add indexes for real predicates, not for every column.
- **Bound everything.** Every request-path query has a row limit, a timeout, and an index that supports it.

## Requirements

### Index design

- Index columns used in selective `WHERE` predicates, `JOIN` keys, and `ORDER BY` of request-path queries. Foreign key columns that are filtered or joined on SHOULD be indexed; PostgreSQL does not create these automatically.
- Order composite index columns by how the query uses them: equality predicates first, then the range or sort column. An index on `(tenant_id, created_at)` serves `WHERE tenant_id = ? ORDER BY created_at DESC LIMIT 50`; an index on `(created_at, tenant_id)` does not serve it well.
- Use partial (PostgreSQL, SQLite) or filtered indexes for a small hot subset (`WHERE status = 'pending'`), and expression indexes when the query filters on an expression (`lower(email)`).
- Use covering indexes (`INCLUDE` in PostgreSQL, or extra trailing columns) only after a plan shows heap or table lookups dominate.
- Remove indexes that monitoring shows are unused, after confirming they do not enforce uniqueness or serve rare but critical jobs.
- Create indexes on large, live tables with the engine's online method; see [migrations](migrations-and-schema-evolution.md#online-ddl-by-engine).

### Reading plans

- Inspect the plan with the engine's tool on production-like data volume and statistics: `EXPLAIN` / `EXPLAIN (ANALYZE, BUFFERS)` in PostgreSQL, `EXPLAIN ANALYZE` / `EXPLAIN FORMAT=TREE` in MySQL, `EXPLAIN QUERY PLAN` in SQLite, `.explain("executionStats")` in MongoDB.
- `EXPLAIN ANALYZE` executes the statement. For `INSERT`, `UPDATE`, or `DELETE`, run it inside a transaction and roll back, and never on production data without authorization.
- Compare estimated and actual row counts. A large mismatch means stale statistics or correlated columns; run `ANALYZE` (or the engine equivalent) before adding indexes.
- Look for full scans of large tables (`Seq Scan`, `type: ALL`, `SCAN table`, `COLLSCAN`), sorts that spill to disk, and nested loops over large inputs.

### Query shape

- Select only needed columns; avoid `SELECT *` in application queries.
- Paginate request-path lists with keyset (seek) pagination on an indexed, unique ordering (`WHERE (created_at, id) < ($1, $2) ORDER BY created_at DESC, id DESC LIMIT 50`). `OFFSET` pagination reads and discards all skipped rows and becomes slower with each page.
- Eliminate N+1 query patterns (one query per item in a loop): use a join, an `IN` list with a bound, or the ORM's eager-loading feature, and verify the query count in a test.
- Keep predicates sargable: avoid wrapping indexed columns in functions or implicit casts (`WHERE date(created_at) = ...`, comparing a string column to a number).
- Set a statement timeout for request paths (`statement_timeout` in PostgreSQL, `max_execution_time` hint or variable for MySQL `SELECT`, `maxTimeMS` in MongoDB).

### Connection pooling

- Use a bounded connection pool in every long-running service. Configure the maximum size, acquisition timeout, maximum lifetime, and idle timeout explicitly.
- Size pools from the database's limit, not from the number of application threads: `(replicas × pool_max) + workers + migrations + admin headroom ≤ server max_connections`. Each PostgreSQL connection is a server process, so more connections beyond the core count usually reduces throughput.
- Use an external pooler (for example PgBouncer) when many application instances or serverless functions connect. In transaction pooling mode, session state does not persist across transactions: do not rely on session-level `SET`, temporary tables, session advisory locks, or `LISTEN`. Set per-request context with transaction-scoped settings (`set_config(..., true)` in PostgreSQL).
- When the pool is exhausted, fail the request quickly with a retryable overload error instead of queueing without bound.

## Recommended practices

- Enable `pg_stat_statements` (PostgreSQL) or the slow query log and Performance Schema (MySQL), and review the top queries by total time each release.
- Track per-query latency percentiles, rows examined versus rows returned, pool wait time, and active connections.
- Re-check plans after major version upgrades and large data growth.

## Implementation examples

PostgreSQL: the examples suite loads 50,000 rows, shows a `Seq Scan` for `WHERE customer_id = 42`, creates the index with `CREATE INDEX CONCURRENTLY`, and asserts the plan now uses it (`tests/test_postgresql.py::test_online_index_and_constraint_patterns`). The same check exists for SQLite (`EXPLAIN QUERY PLAN`) and MongoDB (`COLLSCAN` to `IXSCAN`).

Keyset pagination with a supporting index:

```sql
CREATE INDEX invoice_tenant_created_idx ON invoice (tenant_id, created_at DESC, id DESC);

SELECT id, created_at, amount_minor
FROM invoice
WHERE tenant_id = $1
  AND (created_at, id) < ($2, $3)    -- cursor from the last row of the previous page
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

## Anti-patterns

- Adding an index for every column, or for a query that has not been measured.
- `OFFSET 100000` pagination in user-facing lists.
- Unbounded queries (`SELECT ... FROM events WHERE tenant_id = ?` with no limit) on request paths.
- Running `EXPLAIN ANALYZE DELETE ...` on production "to see the plan".
- Pool size = thread count × replica count, with no relation to the server's capacity.

## Security considerations

- Use parameterized queries for every value; build identifiers (sort column, table name) only from an allowlist. See the [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html).
- Statement timeouts and result limits also limit the impact of expensive queries triggered by abusive input (OWASP API4:2023 unrestricted resource consumption).
- Query logs and plans can contain literal values. Treat slow-query logs as sensitive data.

## Performance considerations

This page is the performance guidance for queries. For read replicas, partitioning, and sharding, see [replication, partitioning, and sharding](replication-partitioning-and-sharding.md); add them only after indexing, query shape, and pooling are fixed.

## Testing requirements

- Add a plan assertion or query-count assertion for queries that have regressed before or that serve hot paths.
- Load test with production-like data volume before release when a change touches a hot query or index.

## AI agent instructions

Before adding an index, show the query and its plan. Prefer fixing query shape over adding indexes. Never run `EXPLAIN ANALYZE` on a data-changing statement outside a rolled-back transaction. When changing pool settings, show the connection budget calculation.

## Verification checklist

- [ ] Plan inspected on representative data; estimated and actual rows are close.
- [ ] New index matches the predicate and sort order, and was created online on large tables.
- [ ] Request-path queries are bounded (limit, timeout) and paginated by keyset.
- [ ] Connection budget across all replicas and tools fits the server limit.

## References

- PostgreSQL 19 documentation, [Using EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html), [Indexes](https://www.postgresql.org/docs/current/indexes.html), and [pg_stat_statements](https://www.postgresql.org/docs/current/pgstatstatements.html); checked 2026-12-07.
- MySQL 9.7 Reference Manual, [Optimization and indexes](https://dev.mysql.com/doc/refman/9.7/en/optimization-indexes.html) and [EXPLAIN](https://dev.mysql.com/doc/refman/9.7/en/explain.html); checked 2026-12-07.
- SQLite, [Query planner](https://www.sqlite.org/queryplanner.html); MongoDB manual, [Indexes](https://www.mongodb.com/docs/manual/indexes/); checked 2026-12-07.
- PgBouncer, [Features and pooling modes](https://www.pgbouncer.org/features.html); checked 2026-12-07.
- [OWASP API Security Top 10:2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/).
- Executable evidence: [database engine examples](../examples/database-engines/README.md).

## Last reviewed

2026-12-07
