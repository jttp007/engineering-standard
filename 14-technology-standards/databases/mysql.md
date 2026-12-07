---
id: technology.database.mysql
status: draft
owner: Data Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# MySQL

## Version context

- MySQL ships two tracks. **LTS** releases change only for fixes and get 5 years of premier plus 3 years of extended support. **Innovation** releases add features and are supported only until the next Innovation release.
- Current LTS lines on 2026-12-07: **9.7 LTS** (April 2026; premier support to April 2031) and **8.4 LTS** (premier support to April 2029). MySQL 8.0 reached end of life in April 2026. From July 2026 MySQL uses calendar versions (26.7, 26.10); the version number alone does not say whether a release is LTS, so check the release notes.
- Production systems SHOULD run an LTS line. Upgrades between LTS lines go one LTS at a time (8.4 to 9.7); skipping an LTS is not supported.
- Managed services (Amazon RDS and Aurora, Azure Database for MySQL, Cloud SQL) and compatible forks (MariaDB, Percona Server) differ in features and defaults. State the exact product.
- Examples on this page were run against MySQL Community Server 9.7.4 (Docker image `mysql:9.7`) with PyMySQL 1.2.4.

## Recommended architecture

- Use InnoDB for all transactional tables. Set character set `utf8mb4` and choose collations deliberately per column where exact matching matters.
- Keep the defaults that protect data: strict SQL mode (`STRICT_TRANS_TABLES`), `innodb_flush_log_at_trx_commit = 1`, and binary logging for PITR and replication.
- Use the vendor's high-availability options (InnoDB Cluster, Group Replication, or the managed service's multi-zone deployment) rather than custom failover scripts.

## Project structure

Keep ordered migrations in the project's migration tool, including users and grants where the platform allows. Keep large-table schema changes (with online schema change tooling) in reviewed runbooks linked from the migration.

## Coding conventions

- `snake_case` identifiers; explicit constraint and index names.
- `BIGINT UNSIGNED AUTO_INCREMENT` or `BINARY(16)` time-ordered UUIDs for keys; `DECIMAL(p,s)` or integer minor units for money; `DATETIME(6)` stored in UTC or `TIMESTAMP` with an explicit session time zone (note `TIMESTAMP` is limited to 2038).
- Declare `CHECK` constraints (enforced since 8.0.16) and foreign keys.
- Bind values with driver placeholders; never interpolate input.
- Use `SELECT ... FOR UPDATE` or atomic `UPDATE` for read-modify-write. Plain reads in the default `REPEATABLE READ` do not prevent lost updates; see [transactions](../../05-databases/transactions-and-concurrency.md).

## Dependency management

Pin server line, client connectors, and migration tooling. Review plugins and components as privileged dependencies. Note removed features when upgrading: `mysql_native_password` authentication was removed in 9.0; accounts must use `caching_sha2_password` or another supported plugin.

## Security requirements

- Separate accounts for application (DML on its schema), migration (DDL), read-only, replication, and admin. Restrict host patterns; never grant `ALL ON *.*` to applications.
- Require TLS for remote connections (`require_secure_transport = ON` or `REQUIRE SSL` per account) and verify server certificates in clients.
- Keep `local_infile` disabled unless needed; restrict `FILE`, `SUPER`, and `PROCESS` privileges.
- Never set `sql_mode = ''` in sessions; non-strict mode silently truncates and coerces data.

## Testing strategy

Run integration tests against the production LTS line in a container or ephemeral instance. Test strict-mode errors, collation-dependent uniqueness, locking behavior under concurrency, migrations with the chosen `ALGORITHM`, grants, and a dump-restore round trip.

## Performance considerations

- Use `EXPLAIN FORMAT=TREE` and `EXPLAIN ANALYZE` (executes the query) on representative data. Enable the slow query log and Performance Schema digests.
- Size `innodb_buffer_pool_size` for the working set. Watch lock waits, deadlocks (`SHOW ENGINE INNODB STATUS`), history list length (long transactions), and replication lag.
- Set `max_execution_time` for request-path `SELECT` statements and a sensible `innodb_lock_wait_timeout` (default 50 seconds is long for web requests).

## Deployment standards

- Always specify `ALGORITHM` and `LOCK` on `ALTER TABLE` so MySQL rejects a change that would block; use gh-ost or pt-online-schema-change for large table copies. See [migrations](../../05-databases/migrations-and-schema-evolution.md).
- Back up with physical backups plus binary logs for PITR; use `mysqldump --single-transaction` only for InnoDB-only logical backups. Test restores.
- Upgrade one LTS line at a time; run the upgrade checker in MySQL Shell first.

## Common anti-patterns

- Relying on case-insensitive default collations for identifiers or tokens.
- Read-modify-write under `REPEATABLE READ` without locking.
- `ALTER TABLE` without `ALGORITHM`/`LOCK` on large production tables.
- Applications connecting as `root`; `GRANT ALL`.
- Mixing MyISAM and InnoDB in transactional workloads.

## Production readiness checklist

- [ ] Supported LTS line and current patch release; upgrade path planned.
- [ ] InnoDB only; `utf8mb4` with deliberate collations; strict SQL mode.
- [ ] Least-privilege accounts; TLS required; no native-password accounts.
- [ ] Binary logging, physical backups, PITR, and restore test evidence.
- [ ] Slow query log or Performance Schema monitoring, lock and replication lag alerts.
- [ ] Lock wait and execution time limits set for application paths.

## Implementation examples

Collation decides uniqueness (verified in `tests/test_mysql.py`):

```sql
CREATE TABLE account (handle VARCHAR(64) NOT NULL, UNIQUE KEY (handle));  -- utf8mb4_0900_ai_ci
INSERT INTO account VALUES ('Jose');
INSERT INTO account VALUES ('josé');      -- ERROR 1062 duplicate entry: case and accent insensitive

CREATE TABLE token (value VARCHAR(64) COLLATE utf8mb4_bin NOT NULL, UNIQUE KEY (value));
-- 'Jose', 'josé', and 'jose' are all distinct here.
```

Serialized read-modify-write:

```sql
START TRANSACTION;
SELECT qty FROM stock WHERE sku = ? FOR UPDATE;
UPDATE stock SET qty = ? WHERE sku = ?;
COMMIT;
```

The [examples suite](../../examples/database-engines/README.md) also verifies the default isolation and SQL mode, a lost update under plain `REPEATABLE READ`, an application user unable to drop tables, rejection of a blocking `ALTER`, and a `mysqldump` restore.

## References

- [MySQL releases: LTS and Innovation](https://dev.mysql.com/doc/refman/9.7/en/mysql-releases.html) and [Oracle Lifetime Support](https://www.oracle.com/support/lifetime-support/); checked 2026-12-07. Release dates cross-checked on [endoflife.date](https://endoflife.date/mysql).
- [MySQL 9.7 Reference Manual](https://dev.mysql.com/doc/refman/9.7/en/): [Server SQL modes](https://dev.mysql.com/doc/refman/9.7/en/sql-mode.html), [Online DDL](https://dev.mysql.com/doc/refman/9.7/en/innodb-online-ddl-operations.html), [Security guidelines](https://dev.mysql.com/doc/refman/9.7/en/security-guidelines.html); checked 2026-12-07.
- [OWASP Database Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Database_Security_Cheat_Sheet.html).

## Last reviewed

2026-12-07
