# Database replication, failover, partitioning and sharding examples

Executable evidence for [replication, partitioning, and sharding](../../05-databases/replication-partitioning-and-sharding.md). The tests build small throwaway clusters in Docker and break them on purpose: they pause replay, cut a standby off the network, kill a primary, bring an old primary back with and without fencing, and route queries through a sharded cluster. Each test checks what the engine actually did.

These are throwaway, loopback-only clusters with generated passwords and keys. They are not a production topology (one standby, one config server, single-member shards), and passing tests are not a production-readiness or high-availability certification.

## What it contains

| File | What it does |
| --- | --- |
| `replab/docker.py` | Runs Docker commands, passing secrets by environment variable name rather than on the command line, and polls for a condition with a deadline (`eventually`). |
| `replab/pg.py` | Starts a PostgreSQL primary and a streaming standby on a private Docker network. A throwaway CA signs the primary's certificate; the standby is cloned with `pg_basebackup` and replicates as a dedicated `replicator` role with `scram-sha-256` over TLS, verifying the certificate (`sslmode=verify-full`). `pg_hba.conf` allows replication only with `hostssl`. `wait_for_replay` gives read-your-writes on the standby by waiting until it has replayed a commit position. |
| `replab/mongo.py` | Starts a three-member MongoDB replica set and a sharded cluster (one config server, two single-member shards, one `mongos`), all with keyfile internal authentication and a `root` user created through the localhost exception. Tests reach each member directly on its published port. |
| `tests/conftest.py` | Skips every test when no Docker daemon is running. |

## What the tests check

27 test cases.

| Test file | Checks |
| --- | --- |
| `tests/test_pg_replication.py` (9) | The standby streams over TLS 1.3 with `verify-full` and the receiver view masks the password; a replication connection without TLS is refused by `pg_hba.conf`; a connection to the primary by IP address fails certificate verification; the standby refuses writes (SQLSTATE 25006); with replay paused, the standby returns stale data, the primary reports lag in bytes, and `wait_for_replay` times out until replay resumes; a `DELETE` without `WHERE` reaches the standby too; a synchronous commit waits for the standby, `statement_timeout` does not end that wait, and a cancelled wait leaves the transaction committed on the primary with a warning; `synchronous_commit = local` skips the wait; `remote_apply` returns only once the standby shows the row; `target_session_attrs=read-write` refuses the standby. |
| `tests/test_pg_failover.py` (3) | With asynchronous replication, a commit the client saw succeed is missing after the standby is promoted (the standby was cut off by a network partition, then the primary was lost); the new primary is on timeline 2. Without fencing, the old primary restarts writable, so two primaries accept different writes for the same key (split brain). Marked as a standby before it restarts, the old primary comes back read-only. |
| `tests/test_pg_partitioning.py` (7) | A filter on the partition key reads one monthly partition; a query without it reads all four; `date_trunc()` on the key defeats pruning; a row with no matching partition is rejected; a default partition accepts it, then blocks creating the partition for that range; a primary key must include the partition key; `DETACH PARTITION CONCURRENTLY` removes a month from the table and keeps it as a table to archive or drop. |
| `tests/test_mongo_replica_set.py` (3) | A `w: "majority"` write survives the loss of the primary. With the primary cut off from both secondaries, a `w: 1` write succeeds and a `w: "majority"` write times out although the primary applied it; after failover neither is on the new primary, and when the old primary rejoins it rolls both back and saves them to a rollback file. A secondary that has stopped applying the oplog returns stale data to a plain read, while a causally consistent session waits (and times out) instead, then reads the write once the secondary catches up. |
| `tests/test_mongo_sharding.py` (5) | A hashed shard key spreads 3,000 documents over both shards; a query on the shard key goes to one shard (`SINGLE_SHARD`), one without it asks both (`SHARD_MERGE`); with a range key on an increasing value, all 2,000 new documents land on the shard that owns the top range; a unique index that does not start with the shard key is refused, and uniqueness per tenant is enforced. |

## Run it

Docker, OpenSSL, and Python 3.11 or newer. The tests use host ports 56001 to 56002, 57101 to 57103, 57201, 57301 to 57302 and 57400 on 127.0.0.1.

```bash
cd examples/database-replication
python -m venv .venv && . .venv/bin/activate
python -m pip install -r requirements.lock
python -m pytest
ruff format --check . && ruff check .
```

Every test file starts and removes its own containers (named `es-rep-*`) and Docker networks. The replica set for the lagging-secondary test starts `mongod` with `enableTestCommands=1` so that the test can stop a secondary applying the oplog with the `rsSyncApplyStop` fail point; never enable test commands in production. Never point these tests at a shared or production database.

## Recorded result

2026-12-08, Linux container, Docker 29.9.3, Python 3.13.18, PostgreSQL 19.0 (`postgres:19`) and MongoDB 9.0.8 (`mongo:9.0`): 27 passed in about 2 minutes, Ruff format and lint clean. Three full runs passed after two timing faults in the tests were fixed (a promotion before the standby had replayed the setup, and a member that had not yet received the signing keys). Eight deliberate bugs were caught: `sslmode=require` instead of `verify-full`, `host` instead of `hostssl` for replication, waiting on the received instead of the replayed position, a standby name that does not match `synchronous_standby_names`, skipping the fence, a plan walker that ignores child nodes, pausing members instead of partitioning the network, and counting a shard's documents through `mongos`. The GitHub Actions `Validate` workflow runs the same suite on every push to `main` and every pull request.

## Findings

- **Pausing a node is not a network partition.** WAL that PostgreSQL had already sent waits in a paused standby's socket buffer and is applied after the pause, so the "lost commit" did not appear until the test disconnected the standby from the network instead. The same was true of the MongoDB rollback test. A failover drill that pauses a process can understate data loss.
- **`statement_timeout` does not bound a synchronous commit.** The wait for the standby happens after the statement has finished, so the client has to cancel it; the cancelled transaction is already committed on the primary.
- **A write concern timeout is not a failed write.** The primary had applied the `w: "majority"` write that timed out; it disappeared only when the old primary rolled it back.

## Limitations

- One standby, one config server and single-member shards: enough to show the behaviour, not a production layout. Elections use MongoDB's default 10-second timeout.
- Fencing is shown by stopping the old primary and marking it as a standby by hand. Real clusters use the platform's mechanism (Patroni with a distributed lock, a cloud provider's managed failover, power or network fencing), which these tests do not exercise.
- Rejoining the old PostgreSQL primary as a working standby needs `pg_rewind` or a fresh clone, which is not tested.
- MySQL replication and partitioning, Citus and Vitess are not exercised.
