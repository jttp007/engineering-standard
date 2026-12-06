---
id: technology.database.sqlite
status: draft
owner: Data Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# SQLite

## Version context

Record the SQLite library version bundled with the application/runtime and enabled compile-time features; a command-line SQLite version may differ from the embedded library.

## Architecture and structure

Use SQLite for embedded/local state, tests, edge deployments, and workloads whose concurrency and availability needs fit its file-based model. It can serve web apps, but validate write concurrency, file access, deployment storage, and backup requirements before multi-instance use.

## Conventions and dependencies

Use explicit schema migrations and parameterized queries. Enable and verify foreign key enforcement on every connection. Set busy timeout and journal mode intentionally; understand WAL file lifecycle.

## Security and testing

Protect the database, journal, and backup files with filesystem permissions and encryption where required. Never accept arbitrary SQL or paths. Test concurrent writers, crash recovery, migrations, backup, and restore on the real deployment filesystem.

## Performance and deployment

Keep transactions short; batch writes intentionally. Use EXPLAIN QUERY PLAN and indexes based on measured queries. WAL can improve reader/writer concurrency but does not create multiple simultaneous writers. Backups must use a safe consistent mechanism.

## Anti-patterns and production readiness

Avoid sharing one SQLite file across unreliable network filesystems, assuming many writers scale linearly, or copying the live file without consistency guarantees. Verify locking, durability mode, disk capacity, backup restore, and single-writer constraints.

## References

- SQLite documentation: https://www.sqlite.org/docs.html
- SQLite appropriate uses: https://www.sqlite.org/whentouse.html
- SQLite WAL: https://www.sqlite.org/wal.html

## Last reviewed

2026-12-05
