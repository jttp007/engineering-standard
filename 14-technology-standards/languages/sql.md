---
id: technology.language.sql
status: draft
owner: Data Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# SQL

## Version context

- SQL is a family of dialects around an ISO standard (ISO/IEC 9075; the current edition is SQL:2023). No engine implements the whole standard, and engines differ in types, `NULL` handling in unique constraints, upsert syntax, identifier quoting, and transactional DDL. Write for the engine you run, and name it in every review.
- Engine versions and support windows are in the engine guides: [PostgreSQL](../databases/postgresql.md) (19 is the newest major on 2026-12-07), [MySQL](../databases/mysql.md) (9.7 LTS and 8.4 LTS), and [SQLite](../databases/sqlite.md). The rules on this page apply to all of them unless a dialect is named.
- Tested versions: SQLite 3.53.1 through Python 3.13's `sqlite3` module, with pytest, Ruff, and mypy strict (see [language examples](../../examples/languages/README.md)). PostgreSQL and MySQL behavior is tested in the [database engine examples](../../examples/database-engines/README.md).

## Recommended architecture and structure

- Keep SQL in version-controlled files or clearly named constants next to the code that runs it, not assembled at run time from fragments. The example keeps named queries in `queries.sql` and parses every one of them in a test, so a typo fails CI instead of production.
- Schema changes go through ordered, reviewed migrations ([migrations and schema evolution](../../05-databases/migrations-and-schema-evolution.md)); never edit a production schema by hand.
- Put invariants in the database: `NOT NULL`, `UNIQUE`, `CHECK`, and foreign keys check every writer, including scripts and other services, not only your application ([data modeling and integrity](../../05-databases/data-modeling-and-integrity.md)).
- Decide where logic lives: queries and constraints in SQL; business workflows in application code. Use stored procedures and triggers only with tests and an owner.

## Backend standards mapping

Apply the [database baseline](../../05-databases/database-baseline.md), [transactions and concurrency](../../05-databases/transactions-and-concurrency.md), [indexing and query performance](../../05-databases/indexing-and-query-performance.md), and [backup, recovery, and retention](../../05-databases/backup-recovery-and-retention.md), and the backend [data integration](../../04-backend/data-integration.md) rules. Set a statement timeout and a lock timeout for application roles.

## Conventions

- List columns explicitly in `SELECT` and `INSERT`; `SELECT *` breaks when columns are added and fetches data you do not need. Use `snake_case`, singular or plural table names consistently, and name constraints and indexes.
- `NULL` means unknown: `NULL = NULL` is `NULL`, not true (use `IS NULL` or `IS NOT DISTINCT FROM`). `x NOT IN (subquery)` returns **no rows at all** if the subquery yields one `NULL`; use `NOT EXISTS`. A test in the example shows both.
- `COUNT(*)` counts rows; `COUNT(column)` counts non-null values. With a `LEFT JOIN`, count a column of the joined table so unmatched rows count as 0, and keep filters on the joined table in the `ON` clause; a `WHERE` filter on it turns the join into an inner join.
- Integer division truncates in most engines (`7 / 2 = 3`); cast to a decimal type first. Store money as integer minor units or `NUMERIC`/`DECIMAL`, never floating point.
- Rows have no order without `ORDER BY`. Add a unique tiebreaker (`ORDER BY paid_on, id`) so pagination and window functions are deterministic.
- Paginate with a keyset (`WHERE id > :after_id ORDER BY id LIMIT :n`) rather than a large `OFFSET`, which rescans skipped rows and shifts when rows are inserted; a test inserts a row mid-way and shows the keyset pages stay stable.
- Use a single-statement upsert (`INSERT ... ON CONFLICT ... DO UPDATE` in PostgreSQL and SQLite, `INSERT ... ON DUPLICATE KEY UPDATE` in MySQL) instead of read-then-write, which races.

## Dependencies and security

- Bind every value as a parameter. Identifiers (table and column names, sort direction) cannot be parameters: choose them from an allowlist in code. The example shows the same hostile string dropping into the SQL text through an f-string and staying inert data when bound.
- Give each application a role with only the privileges it needs (no DDL, no superuser, no access to other schemas), and separate migration credentials from runtime credentials. See [secure FastAPI](../../examples/secure-fastapi/README.md) for a full application example.
- Treat dynamic SQL inside stored procedures the same way: `EXECUTE format(...)` with `%I`/`%L` in PostgreSQL or prepared statements in MySQL, never concatenation.
- Keep personal data out of query logs and error messages; restrict who can read slow-query logs.

## Testing and performance

- Test SQL against the real engine and version you deploy, not a mock and not a different engine. Engines disagree on details that matter: in SQLite, `STRICT` tables still store the text `'12'` as the integer 12 (only `'twelve'` is rejected), and foreign keys are **off** unless every connection runs `PRAGMA foreign_keys = ON` outside a transaction. Both are tested in the example.
- Test constraints by inserting bad rows and expecting rejection, and test that a failed transaction leaves no partial write. Test migrations forward on a copy of production-shaped data.
- Read the query plan (`EXPLAIN`, `EXPLAIN ANALYZE` in PostgreSQL, `EXPLAIN QUERY PLAN` in SQLite) for important queries; the example asserts that a lookup uses its composite index. Index for the predicates you filter and sort on, in that order; avoid wrapping indexed columns in functions; fix N+1 query patterns at the application layer.
- Keep transactions short, and never hold one open while waiting on a user or a network call.

## Deployment and anti-patterns

- Ship schema changes as backward-compatible migrations (expand, migrate, contract) so old and new application versions can run together during a rollout, with lock timeouts and tested rollback or roll-forward plans.
- Anti-patterns: string-built SQL; `SELECT *` in application code; `NOT IN` with a nullable subquery; `OFFSET` pagination on large tables; missing `ORDER BY`; validation only in the application; floating-point money; read-then-write instead of an upsert or a constraint; long transactions; testing on a different engine than production; assuming a `PRAGMA` or setting took effect without checking.

## Production readiness

- [ ] Every query parameterized; identifiers allowlisted; least-privilege runtime role.
- [ ] Constraints enforce the data rules; foreign keys verified to be on.
- [ ] Queries tested on the production engine and version; important plans reviewed.
- [ ] Statement and lock timeouts set; transactions short.
- [ ] Migrations reviewed, backward compatible, and rehearsed; backups restore-tested.

## Implementation example

```sql
-- The trap: NOT IN returns no rows at all if the subquery yields any NULL.
SELECT a.email FROM account AS a
WHERE a.id NOT IN (SELECT m.manager_id FROM account AS m);

-- Correct even when the subquery can produce NULL.
SELECT a.email FROM account AS a
WHERE NOT EXISTS (SELECT 1 FROM account AS m WHERE m.manager_id = a.id);

-- Keyset pagination: stable under inserts and served by the primary key.
SELECT id, email FROM account WHERE id > :after_id ORDER BY id LIMIT :page_size;
```

The schema, named queries, and 15 tests are in [`examples/languages/sql`](../../examples/languages/README.md). Removing the date `CHECK` from the schema failed the constraint test.

## References

- [ISO/IEC 9075-1:2023 (SQL framework)](https://www.iso.org/standard/76583.html); checked 2026-12-07.
- [SQLite: STRICT tables](https://www.sqlite.org/stricttables.html), [foreign key support](https://www.sqlite.org/foreignkeys.html), and [UPSERT](https://www.sqlite.org/lang_upsert.html).
- [PostgreSQL: subquery expressions (`NOT IN` and `NULL`)](https://www.postgresql.org/docs/current/functions-subquery.html) and [using EXPLAIN](https://www.postgresql.org/docs/current/using-explain.html).
- [MySQL: INSERT ... ON DUPLICATE KEY UPDATE](https://dev.mysql.com/doc/refman/en/insert-on-duplicate.html).
- [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html) and [Query Parameterization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Query_Parameterization_Cheat_Sheet.html).
- [Python sqlite3: transaction control](https://docs.python.org/3/library/sqlite3.html#transaction-control).
- Executable evidence: [language examples](../../examples/languages/README.md) and [database engine examples](../../examples/database-engines/README.md).

## Last reviewed

2026-12-07
