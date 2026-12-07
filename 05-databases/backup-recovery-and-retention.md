---
id: data.backup-recovery-and-retention
status: draft
owner: Data Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Backup, recovery, and data retention

## Objective

Be able to restore the right data to a known point in time within the agreed recovery objectives, and keep data no longer than it is needed.

## Scope

Covers backup types, point-in-time recovery, restore testing, backup security, retention, and deletion. Disaster recovery for whole environments, immutable backup vaults, and recovery drills are in [backup and disaster recovery](../08-infrastructure/backup-and-disaster-recovery.md). Legal retention obligations come from the organization's legal and compliance owners; this page describes the engineering controls.

## Engineering principles

- **A backup that has not been restored is a hope, not a backup.**
- **Recovery objectives come from the business.** RPO (maximum acceptable data loss) and RTO (maximum acceptable downtime) are product requirements, set before choosing a backup method.
- **Every copy of data is in scope.** Replicas, snapshots, exports, logs, caches, and analytics copies follow the same retention and deletion rules as the primary.

## Requirements

### Backup design

- Define RPO and RTO per data store, and record them with the owner.
- Combine backup types to meet them:
  - **Physical or snapshot backups** (for example `pg_basebackup`, managed snapshots, MySQL Enterprise Backup or Percona XtraBackup) for fast full restores.
  - **Continuous log archiving** (PostgreSQL WAL archiving, MySQL binary logs, MongoDB oplog in managed backups) for point-in-time recovery (PITR) to just before an incident.
  - **Logical backups** (`pg_dump`, `mysqldump --single-transaction`, `mongodump`) for portability, single-table recovery, and long-term archives. Logical dumps alone rarely meet a tight RPO on large databases.
- Backups MUST be consistent. Use the engine's tools; never copy live database files with generic file copy (for SQLite, use the online backup API or `VACUUM INTO`).
- Keep at least one copy in a separate account, project, or location from production, protected against deletion by production credentials (immutable or object-lock storage, separate access).

### Restore testing

- Restore into a clean, isolated environment on a schedule (at least quarterly, and after major changes to the database or backup tooling) and after every backup-tool change.
- A restore test verifies more than "the command succeeded": row or document counts and checksums for key tables, constraints and indexes present, application smoke test against the restored data, and the measured time compared with the RTO.
- Practice PITR to a specific timestamp at least once a year.
- Record each test (date, backup used, duration, data checks, issues) as evidence.

### Security of backups

- Encrypt backups at rest and in transit. Keep keys separate from the backups, and confirm key recovery is part of the restore runbook.
- Restrict backup read access to a small set of identities; reading a backup is reading the whole database.
- Restored environments containing production data MUST have production-level access controls, or the data must be masked before wider access.

### Retention and deletion

- Define retention per data class (for example: session data 30 days, invoices for the legal retention period, audit logs per policy) with the data owner.
- Implement retention as scheduled, monitored jobs (dropping time partitions, TTL indexes in MongoDB, key expiry in Redis, batched deletes) rather than manual cleanup.
- Deleting a record does not remove it from backups, replicas that lag, logs, or exports. Document how long deleted data persists in each copy (the residual window) and make backup retention consistent with deletion commitments.
- A legal hold suspends deletion for named data; implement it as an explicit flag checked by retention jobs.

## Recommended practices

- Automate a restore test in CI or a scheduled job for at least one critical database, with alerting on failure.
- Alert when a backup or log archive job fails or when the newest backup is older than the RPO.
- Use managed PITR where available, and still test restores yourself.

## Implementation examples

The examples suite performs a backup-restore round trip for each engine and checks data and constraints after restore:

- PostgreSQL 19: `pg_dump --format=custom` piped into `pg_restore --exit-on-error` into a new database; row count, sum, and a `CHECK` constraint verified.
- MySQL 9.7: `mysqldump --single-transaction --routines --triggers`; row count, sum, and `CHECK` constraint verified.
- MongoDB 9.0: `mongodump --archive` and `mongorestore --nsFrom/--nsTo` into a new database; document count, sum, and unique index verified.
- SQLite: online backup API; `PRAGMA integrity_check` and `PRAGMA foreign_key_check` verified.

A restore check of this shape belongs in every restore test:

```sql
-- Run on source (at backup time) and on the restored copy; results must match.
SELECT count(*) AS rows, sum(amount_minor) AS total, max(id) AS max_id FROM ledger;
```

## Anti-patterns

- Treating replication, RAID, or a cloud provider's durability as a backup.
- Backups readable or deletable with the application's credentials.
- Backup retention longer than the deletion promise made to users, without documenting it.
- Restore runbooks that have never been executed.
- Copying a live SQLite or database data directory with `cp`.

## Security considerations

Backups are a common source of data breaches because they are copied and forgotten. Inventory every backup location, apply the [secrets management](../06-security/secrets-management.md) rules to backup credentials and keys, and include backups in [threat models](../06-security/threat-modeling.md).

## Performance considerations

Logical dumps of large databases are slow to take and slower to restore (indexes rebuild). Measure restore time on production-sized data; it is usually the deciding factor for RTO.

## Testing requirements

Restore tests are tests. Automate them where possible and record evidence. Include a restore test before risky migrations and major version upgrades.

## AI agent instructions

Before any destructive operation (drop, truncate, bulk delete, contract migration), confirm a recent verified backup exists and say so. Never claim backups are working without a restore test result. Use engine-native consistent backup tools in scripts.

## Verification checklist

- [ ] RPO and RTO are defined per data store, and the backup method meets them.
- [ ] Off-account, deletion-protected, encrypted copies exist.
- [ ] A restore test with data checks ran within the required period and met the RTO.
- [ ] Retention jobs run and are monitored; residual retention windows are documented.

## References

- PostgreSQL 19 documentation, [Backup and restore](https://www.postgresql.org/docs/current/backup.html) and [Continuous archiving and PITR](https://www.postgresql.org/docs/current/continuous-archiving.html); checked 2026-12-07.
- MySQL 9.7 Reference Manual, [Backup and recovery](https://dev.mysql.com/doc/refman/9.7/en/backup-and-recovery.html); checked 2026-12-07.
- MongoDB manual, [Backup methods](https://www.mongodb.com/docs/manual/core/backups/); checked 2026-12-07.
- SQLite, [Online backup API](https://www.sqlite.org/backup.html) and [VACUUM INTO](https://www.sqlite.org/lang_vacuum.html#vacuuminto); checked 2026-12-07.
- NIST [SP 800-34 Rev. 1](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final), Contingency Planning Guide for Federal Information Systems.
- Executable evidence: [database engine examples](../examples/database-engines/README.md).

## Last reviewed

2026-12-07
