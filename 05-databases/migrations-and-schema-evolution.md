---
id: data.migrations-and-schema-evolution
status: draft
owner: Data Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Migrations and schema evolution

## Objective

Change schemas and data without downtime, data loss, or a deploy that cannot be rolled back, while old and new application versions run side by side.

## Scope

Covers versioned migrations, expand-migrate-contract, online DDL per engine, data backfills, and document schema evolution. Release orchestration and deployment strategies are in [delivery baseline](../07-devops/delivery-baseline.md). API compatibility is in [API design](../04-backend/api-design.md).

## Engineering principles

- **During a rolling deploy, two versions of the code use one schema.** Every migration must be compatible with the version before it and the version after it.
- **Roll forward by default.** Down-migrations that drop columns or data are rarely safe in production. Make each step small enough that the fix is another forward step, and keep the data needed to recover.
- **A migration is production code.** It is versioned, reviewed, tested on realistic data, and observable while it runs.

## Requirements

### Process

- Manage schema changes with a migration tool that records applied versions in the database (for example Flyway, Liquibase, Alembic, Django migrations, Prisma Migrate, golang-migrate, or the framework's tool). MUST NOT apply manual DDL to shared environments outside this record.
- Migrations MUST be immutable once applied anywhere shared. Fix mistakes with a new migration.
- Run migrations with a dedicated migration identity that has DDL rights. The application's runtime identity MUST NOT have DDL rights. See [database baseline](database-baseline.md#security).
- Run migrations as an explicit deploy step (a job before the rollout), not implicitly from every application instance at startup, unless the tool takes a lock and the team has accepted that coupling.
- Take and verify a recent backup or snapshot before any destructive step. See [backup, recovery, and retention](backup-recovery-and-retention.md).
- Production migrations require explicit authorization and a written plan for long-running or locking steps.

### Expand, migrate, contract

Break every incompatible change into compatible releases:

| Step | Schema | Code |
| --- | --- | --- |
| 1. Expand | Add the new column, table, or index. New columns are nullable or have a constant default. | Old code ignores it. |
| 2. Dual write | No change. | Release writes both old and new shape; reads the old. |
| 3. Backfill | Copy existing data in bounded batches. | No change. |
| 4. Switch reads | Add constraints on the new shape (`NOT NULL`, foreign keys) once backfilled, using validation steps that avoid long locks. | Release reads the new shape, still writes both. |
| 5. Contract | Drop the old column or table in a later release, after no running version uses it and a backup exists. | Release stops writing the old shape first. |

Renames are the most common trap: a column rename is a drop plus an add from the point of view of the old code. Never rename in one step on a live system.

### Online DDL by engine

| Change | PostgreSQL 19 | MySQL 9.7 (InnoDB) | SQLite |
| --- | --- | --- | --- |
| Add nullable column or constant default | Metadata only, brief lock | `ALGORITHM=INSTANT` | `ALTER TABLE ADD COLUMN` (fast; restrictions apply) |
| Add index | `CREATE INDEX CONCURRENTLY` (cannot run inside a transaction; on failure leaves an `INVALID` index to drop and retry) | `ALGORITHM=INPLACE, LOCK=NONE` | `CREATE INDEX` blocks writers for its duration |
| Add `CHECK` or foreign key | `ADD CONSTRAINT ... NOT VALID`, then `VALIDATE CONSTRAINT` | Validates during the `ALTER`; check algorithm support | Requires a table rebuild |
| Add `NOT NULL` | `ADD CONSTRAINT ... NOT NULL col NOT VALID`, then `VALIDATE` (PostgreSQL 18+) | `MODIFY` with table copy; plan it | Table rebuild |
| Change column type | Table rewrite under an exclusive lock; use expand-contract instead | Table copy; use expand-contract or an online schema change tool | Table rebuild |

- In PostgreSQL, set `lock_timeout` (for example `SET lock_timeout = '5s'`) before DDL. A DDL statement waiting for a lock blocks every later query on the table, so it is better to fail and retry than to wait.
- In MySQL, always state `ALGORITHM` and `LOCK`. MySQL then rejects the statement if it cannot meet them, instead of silently running a blocking table copy.
- For very large MySQL tables, use a reviewed online schema change tool (for example gh-ost or pt-online-schema-change) and test it with your replication topology.

### Backfills

- Backfill in bounded batches (for example 1,000 to 10,000 rows) with short transactions, keyed by primary key ranges, and with a pause between batches. Make backfills idempotent and resumable.
- Monitor replication lag, lock waits, and error rates during backfills, and stop automatically above a threshold.
- Do not combine a large backfill with a schema change in one transaction.

### Document databases

- Version document shapes (`schema_version` field) when readers must handle more than one shape. Readers MUST tolerate the old and new shape during the transition; migrate lazily on write or with a bounded background job.
- Update schema validators in the same expand-contract order: relax first, migrate data, then tighten. In MongoDB, use `validationLevel: "moderate"` during transitions if existing documents do not yet conform.

## Recommended practices

- Keep schema changes and code changes in separate deploys for anything beyond additive changes.
- Generate a schema diff (or dump) in CI and review it with the migration.
- Rehearse long migrations on a restored copy of production data and record the duration and lock behavior.

## Implementation examples

PostgreSQL: add a required, validated foreign key to a large live table without a long blocking scan:

```sql
SET lock_timeout = '5s';

-- Release N: expand
ALTER TABLE invoice ADD COLUMN billing_account_id bigint;              -- metadata only
CREATE INDEX CONCURRENTLY invoice_billing_account_idx ON invoice (billing_account_id);

-- Backfill in batches from application code or a job, then:
ALTER TABLE invoice
  ADD CONSTRAINT invoice_billing_account_fk FOREIGN KEY (billing_account_id)
  REFERENCES billing_account (id) NOT VALID;                           -- brief lock, no scan
ALTER TABLE invoice VALIDATE CONSTRAINT invoice_billing_account_fk;   -- scans; allows reads and writes
ALTER TABLE invoice ADD CONSTRAINT invoice_billing_account_nn NOT NULL billing_account_id NOT VALID;
ALTER TABLE invoice VALIDATE CONSTRAINT invoice_billing_account_nn;
```

MySQL: make the database refuse a blocking change:

```sql
ALTER TABLE account ADD COLUMN plan VARCHAR(16) NULL, ALGORITHM=INSTANT;
-- Fails with error 1846 instead of copying the table:
ALTER TABLE account MODIFY region INT, ALGORITHM=INPLACE, LOCK=NONE;
```

The examples suite verifies these behaviors, including that a constant-default column does not rewrite a PostgreSQL table while a type change does, and an expand-backfill-contract rename in SQLite.

## Anti-patterns

- Renaming or dropping a column in the same release that stops using it.
- `ALTER TABLE ... ADD COLUMN ... NOT NULL` without a default on a populated table.
- Building indexes on large live tables without the online method.
- Editing a migration file that has already run in a shared environment.
- One migration that changes schema and backfills millions of rows in one transaction.
- Relying on an automatic down-migration to undo data loss.

## Security considerations

- Migration credentials are high-privilege; scope them to the deploy job and rotate them. See [secrets management](../06-security/secrets-management.md).
- Review migrations that change grants, row-level security policies, or encryption settings as security changes.
- Backfills that copy personal data into a new column also copy its retention and deletion obligations.

## Performance considerations

Measure lock duration and I/O on a production-sized copy. Schedule rewrites for low-traffic periods with a tested abort plan. Watch replica lag: large backfills and rewrites generate WAL or binlog volume that replicas must apply.

## Testing requirements

- CI applies all migrations from an empty database and from the previous release's schema, on the production engine and major version.
- Run the previous application version's integration tests against the new schema (backward compatibility) before contracting.
- Test that a failed migration can be resumed or re-run safely.

## AI agent instructions

Write migrations as new, ordered files in the project's existing tool. Split incompatible changes into expand-migrate-contract releases and say which release each step belongs to. Use the engine's online DDL options and a lock timeout. Never run a migration against production, or write a destructive down-migration, without explicit authorization and a verified backup.

## Verification checklist

- [ ] Each migration is compatible with the previous and next application versions.
- [ ] Locking behavior is known for each statement on the target engine and table size; online options and lock timeouts are set.
- [ ] Backfills are batched, idempotent, resumable, and monitored.
- [ ] A verified backup exists before the contract step.
- [ ] CI applied the migrations on the production engine version.

## References

- PostgreSQL 19 documentation, [ALTER TABLE](https://www.postgresql.org/docs/current/sql-altertable.html) and [CREATE INDEX: building indexes concurrently](https://www.postgresql.org/docs/current/sql-createindex.html#SQL-CREATEINDEX-CONCURRENTLY); checked 2026-12-07.
- MySQL 9.7 Reference Manual, [Online DDL operations](https://dev.mysql.com/doc/refman/9.7/en/innodb-online-ddl-operations.html); checked 2026-12-07.
- SQLite, [ALTER TABLE](https://www.sqlite.org/lang_altertable.html); checked 2026-12-07.
- MongoDB manual, [Specify validation level for existing documents](https://www.mongodb.com/docs/manual/core/schema-validation/specify-validation-level/); checked 2026-12-07.
- Executable evidence: [database engine examples](../examples/database-engines/README.md).

## Last reviewed

2026-12-07
