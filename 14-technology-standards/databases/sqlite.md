---
id: technology.database.sqlite
status: draft
owner: Data Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# SQLite

## Version context

- SQLite is a library linked into the application, not a server. The version that matters is the library your runtime loads (`sqlite3.sqlite_version` in Python, `SELECT sqlite_version()`), which can differ from the `sqlite3` command-line tool.
- Latest release on 2026-12-07: 3.54.1 (2026-10-16). SQLite has no fixed support windows; upgrade the bundled library with your runtime or driver, and read the release notes for fixes.
- Examples on this page were run with SQLite 3.53.1 as bundled with Python 3.14.6.

## Recommended architecture

- Good fits: embedded and desktop apps, local-first and edge storage, test fixtures, single-node services with modest write concurrency, and read-heavy sites on one host.
- Poor fits: many concurrent writers, several application servers sharing one database file, or a file on a network file system. Move to a server database when write contention or multi-host access is required.
- Use WAL journal mode for services: readers do not block the writer and the writer does not block readers, but there is still only one writer at a time.

## Project structure

Keep schema changes in ordered migrations, and keep the per-connection setup in one function that every code path uses to open the database.

## Coding conventions

- Apply these settings on every new connection; most are not stored in the file: `PRAGMA foreign_keys = ON`, `PRAGMA busy_timeout = <ms>`. Set `PRAGMA journal_mode = WAL` once (it persists). Choose `PRAGMA synchronous` deliberately (`FULL` for maximum durability; `NORMAL` in WAL mode trades the last transactions on power loss for speed).
- Use `STRICT` tables so type mismatches fail instead of being stored with type affinity.
- Use `BEGIN IMMEDIATE` for transactions that will write, so lock acquisition happens at the start and `busy_timeout` applies.
- Bind values with `?` placeholders.

## Dependency management

Pin the driver and know which SQLite library it bundles or links. Track compile-time options that affect behavior (for example JSON and FTS support, `SQLITE_DEFAULT_FOREIGN_KEYS`).

## Security requirements

- Protect the database file and its `-wal` and `-shm` files with filesystem permissions; they contain the same data. Encrypt at rest with disk encryption or a vetted SQLite encryption extension when required.
- Never let user input choose file paths, `ATTACH` targets, or extension loading. Keep extension loading disabled.
- Parameterize all values.

## Testing strategy

Tests can use a temporary file database with the same per-connection setup as production. Test foreign key enforcement, `STRICT` type errors, concurrent writer behavior (`SQLITE_BUSY` handling), crash-safe backup, and migrations.

## Performance considerations

- Keep write transactions short; batch many inserts in one transaction.
- Use `EXPLAIN QUERY PLAN` and add indexes for measured predicates. Run `PRAGMA optimize` periodically (for example on connection close in long-lived apps).
- If writers time out waiting for the lock, reduce transaction length first; then consider a single writer queue in the application or a server database.

## Deployment standards

- Store the file on local disk, never on NFS or SMB shares.
- Back up with the online backup API, `VACUUM INTO`, or a tool that uses them (for example Litestream for continuous replication). Never copy the live file with `cp`.
- Check `PRAGMA integrity_check` and `PRAGMA foreign_key_check` after restore and as a scheduled health check.

## Common anti-patterns

- Forgetting `PRAGMA foreign_keys = ON` on some connections, so constraints are silently not enforced.
- Several processes on different hosts writing the same file.
- Long write transactions that cause `database is locked` errors elsewhere.
- Copying a live database file as a backup.

## Production readiness checklist

- [ ] One connection factory applies `foreign_keys`, `busy_timeout`, and the chosen `synchronous` level.
- [ ] WAL mode on local disk; single-writer limits understood and measured.
- [ ] Online backup, off-host copy, and restore check with `integrity_check`.
- [ ] File permissions restrict access; encryption where required.
- [ ] Library version recorded and updated with the runtime.

## Implementation examples

Per-connection setup and an online backup (from `tests/test_sqlite.py`):

```python
import sqlite3


def connect(path, *, busy_timeout_ms: int = 5000) -> sqlite3.Connection:
    conn = sqlite3.connect(path, isolation_level=None)  # explicit BEGIN/COMMIT
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute(f"PRAGMA busy_timeout = {int(busy_timeout_ms)}")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def backup(source: sqlite3.Connection, target_path) -> None:
    target = sqlite3.connect(target_path)
    try:
        source.backup(target)  # consistent while the source stays in use
    finally:
        target.close()
```

The [examples suite](../../examples/database-engines/README.md) verifies that a connection without the pragma accepts an orphan row, that `STRICT` rejects wrong types while ordinary tables coerce them, that a second writer gets `database is locked` while readers continue in WAL mode, and that the backup passes integrity checks.

## References

- [SQLite release history](https://www.sqlite.org/changes.html); checked 2026-12-07.
- SQLite documentation: [Appropriate uses](https://www.sqlite.org/whentouse.html), [WAL](https://www.sqlite.org/wal.html), [Foreign keys](https://www.sqlite.org/foreignkeys.html), [STRICT tables](https://www.sqlite.org/stricttables.html), [PRAGMA statements](https://www.sqlite.org/pragma.html), [Backup API](https://www.sqlite.org/backup.html), [How to corrupt an SQLite database file](https://www.sqlite.org/howtocorrupt.html); checked 2026-12-07.

## Last reviewed

2026-12-07
