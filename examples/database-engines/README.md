# Database engine examples

Executable evidence for the [database standards](../../05-databases/database-baseline.md) and the database [technology guides](../../14-technology-standards/README.md). Each test demonstrates one behavior a page relies on: an anomaly, a control that prevents it, or a backup that restores.

These are throwaway, loopback-only engines with generated passwords. They are not a production configuration, and passing tests are not a security or production-readiness certification.

## What is covered

| File | Engine and version used | Demonstrates |
| --- | --- | --- |
| `tests/test_sqlite.py` | SQLite 3.53.1 (bundled with Python 3.14.6) | Per-connection foreign keys, `STRICT` tables, parameterized queries, single writer under WAL, online backup with integrity checks, `RESTRICT` deletes, expand-backfill-contract, query plan change after indexing |
| `tests/test_postgresql.py` | PostgreSQL 19.0 | Lost update and two fixes, `REPEATABLE READ` first-updater abort, write skew under `REPEATABLE READ` versus `SERIALIZABLE`, row-level security failing closed, least-privilege role, `CREATE INDEX CONCURRENTLY`, `NOT VALID`/`VALIDATE`, metadata-only versus rewriting `ALTER`, `EXPLAIN ANALYZE` side effects, `pg_dump`/`pg_restore` |
| `tests/test_mysql.py` | MySQL Community 9.7.4 LTS | Default isolation and strict mode, truncation in permissive mode, collation-dependent uniqueness, `FOR UPDATE`, lost update under plain `REPEATABLE READ`, least-privilege user, `ALGORITHM=INSTANT` and refused blocking `ALTER`, `mysqldump` restore |
| `tests/test_mongodb.py` | MongoDB 9.0.8 (single-node replica set with authentication) | Operator injection and its fix, `$jsonSchema` validation, `COLLSCAN` to `IXSCAN`, unique index, transaction rollback and `with_transaction`, role confinement, `mongodump`/`mongorestore` |
| `tests/test_redis.py` | Redis 8.12.1 | Cache-aside with outage fallback, owner-checked lock release, atomic rate limit, `noeviction` versus `allkeys-lru`, ACL user limits |
| `tests/test_doc_snippets.py` | PostgreSQL 19.0 | Runs the SQL published in the data modeling, indexing, and migration pages |

## Run it

Requirements: Docker, Bash, OpenSSL, and Python 3.11 or later. On Windows, run the commands from WSL or Git Bash with Docker Desktop running.

```bash
cd examples/database-engines
python -m venv .venv && . .venv/bin/activate
python -m pip install -r requirements.lock
bash scripts/engines.sh up    # starts postgres:19, mysql:9.7, mongo:9.0, redis:8.12 on 127.0.0.1
python -m pytest
ruff format --check . && ruff check .
bash scripts/engines.sh down  # removes the containers and .engines.env
```

`scripts/engines.sh up` generates single-use passwords into `.engines.env` (git-ignored, mode 600). The SQLite tests run without Docker; engine tests are skipped with a message if the engines are not running. Override images with `PG_IMAGE`, `MYSQL_IMAGE`, `MONGO_IMAGE`, or `REDIS_IMAGE` to test other versions.

Never point these tests at a shared or production database: they create and drop databases, users, and roles.

## Recorded result

2026-12-07, Linux container, Python 3.14.6: 38 passed, Ruff format and lint clean. The GitHub Actions `Validate` workflow runs the same suite on every push to `main` and every pull request.

## Limitations

- Single-node engines. Replication lag, failover, partitioning, and sharding are exercised in [`examples/database-replication`](../database-replication/README.md).
- Client tools inside containers receive passwords through environment variables (`MYSQL_PWD`, a shell variable for `mongodump`). That is acceptable for throwaway local engines only; production backup jobs should use option files, credential helpers, or platform IAM.
- Timing-based assertions (lock waits) use generous timeouts; a heavily loaded machine could still make them flaky.
