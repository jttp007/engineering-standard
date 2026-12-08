---
id: data.replication-partitioning-and-sharding
status: draft
owner: Data Standards Maintainer
last_reviewed: 2026-12-08
next_review: 2027-06-08
---
# Replication, partitioning, and sharding

## Objective

Add availability and scale to a database only when measured need justifies it, and with consistency, failover, and recovery designed in rather than discovered during an incident.

## Scope

Covers replicas for availability and reads, failover and fencing, table partitioning, and sharding across nodes, with PostgreSQL and MongoDB behaviour tested in [`examples/database-replication`](../examples/database-replication/README.md). Single-node tuning comes first: see [indexing and query performance](indexing-and-query-performance.md). Consistency models and partition tolerance in general are in [distributed systems](../01-architecture/distributed-systems.md).

## Engineering principles

- **Scale in order of cost.** Fix queries and indexes, then add memory or a larger instance (vertical scaling), then read replicas or caching, then partitioning, and shard last. Each step adds operational cost that a small team pays every day.
- **A replica is not a backup.** Replication copies mistakes (a bad `DELETE`, a corrupt write) within seconds. See [backup, recovery, and retention](backup-recovery-and-retention.md).
- **Every replica read is a consistency decision.** Decide which reads can be stale and by how much.
- **An acknowledged write is only as durable as its acknowledgement.** With asynchronous replication, or MongoDB `w: 1`, a commit the client saw succeed can vanish at failover. The example loses one in each engine.

## When to use what

| Need | Use | Do not use it for |
| --- | --- | --- |
| Survive the loss of a node or zone | Synchronous or semi-synchronous standby with automated, tested failover (managed high availability or an orchestrator such as Patroni for PostgreSQL, InnoDB Cluster or Group Replication for MySQL, a three-member replica set for MongoDB) | Read scaling, if the standby must stay idle |
| Offload reporting or read-heavy, staleness-tolerant queries | Asynchronous read replicas | Reads that must see the user's own write |
| Manage a very large table's life cycle (drop old months, keep indexes small) | Declarative partitioning by time or key on one node | Speeding up arbitrary queries; queries that do not filter on the partition key get slower |
| Write volume or data size beyond one node's capacity, after vertical scaling | Sharding by a key with high cardinality and even load (often `tenant_id`) | Small or medium systems; it multiplies operational work |

## Requirements

### Replication and failover

- Define recovery point objective (RPO, how much committed data may be lost) and recovery time objective (RTO, how long recovery may take) before choosing synchronous or asynchronous replication. Asynchronous replication can lose the last transactions on failover.
- Failover MUST be tested on a schedule (game day or managed-service failover test), including application reconnection, DNS or endpoint change, and connection pool behavior.
- Fence the old primary during failover so two nodes never accept writes at once (split brain). Use the platform's mechanism; do not script a homemade failover without fencing. An unfenced PostgreSQL primary that restarts after its standby was promoted comes back writable on the old timeline; it MUST return only as a standby (with `standby.signal`) and be rewound with `pg_rewind` or re-cloned before it follows the new primary.
- Failover drills MUST cut the network (or stop the node) rather than pause a process. Data already sent to a paused node waits in its socket buffer and is applied when it resumes, so a pause hides the data loss a real partition causes.
- Monitor replication lag and alert on it; a lagging standby means a larger RPO at failover.
- Replicas MUST authenticate with a dedicated replication identity and replicate over TLS that verifies the server certificate. In PostgreSQL, allow replication only through `hostssl` lines in `pg_hba.conf` and use `sslmode=verify-full` in the standby's `primary_conninfo`; `sslmode=require` encrypts but accepts any certificate.
- With synchronous replication, choose the level per transaction: `remote_apply` when a later read on the standby must see the commit, `local` for writes that may lose the last seconds. A commit waiting for an unavailable synchronous standby waits indefinitely: `statement_timeout` does not end that wait, and a client that cancels it gets a warning while the transaction stays committed on the primary. Monitor synchronous standbys and have a runbook for removing one.
- In MongoDB, use write concern `majority` for data that must survive failover; writes acknowledged by only the primary can be rolled back. Treat a write concern timeout as an unknown outcome, not a failure: the primary may have applied the write, and it is kept or rolled back depending on what happens next. Retry with an idempotent operation, and reconcile documents that a rollback saves to `rollback/` files on the old primary.

### Reading from replicas

- Route a read to a replica only when the caller tolerates its lag. Read-your-own-writes paths (a page shown right after a save) MUST read from the primary, or wait until the replica has applied the write: in PostgreSQL, record `pg_current_wal_lsn()` after the commit and wait until the standby's `pg_last_wal_replay_lsn()` reaches it (the received position is not enough); in MongoDB, read in a causally consistent session, which waits for the secondary instead of returning stale data.
- Connections that write MUST refuse a standby, for example with `target_session_attrs=read-write` in libpq, so a stale DNS name or connection string cannot send writes to a read-only node.
- Bound acceptable lag and stop routing to a replica that exceeds it.
- Replicas need the same security controls, patching, and access review as the primary.

### Partitioning

- Partition only with a clear key that almost every query and every retention job filters on (usually time). Verify partition pruning in query plans. Filter on the key itself: a function on the key, such as `date_trunc()` on a `timestamptz`, prevents pruning and reads every partition.
- Automate partition creation ahead of time and retention by detaching or dropping old partitions (`DETACH PARTITION ... CONCURRENTLY` in PostgreSQL avoids blocking queries on the parent). Test what happens when a row arrives for a partition that does not exist: without a default partition PostgreSQL rejects it; with one, the row is kept, but creating the partition for that range then fails until the row is moved.
- Unique constraints on a partitioned table must include the partition key in PostgreSQL and MySQL. Design keys accordingly.

### Sharding

- Shard only with evidence (measured write throughput, storage, or working-set size beyond the largest practical single node) and an ADR.
- Choose the shard key for high cardinality, even distribution, and query locality. Most queries and every transaction that must be atomic SHOULD hit one shard. Avoid monotonically increasing keys as the only shard key in range-sharded systems; they concentrate writes on one shard.
- Plan resharding, cross-shard queries, global uniqueness, backups that are consistent across shards, and per-shard failover before going live. A sharded collection enforces uniqueness only for indexes that start with the shard key: MongoDB refuses a unique index on `email` in a collection sharded by `tenant_id`, so a globally unique value needs its own collection or table keyed by that value.
- Check routing in plans: a query with the shard key goes to one shard (`SINGLE_SHARD` in MongoDB's explain output); one without it asks every shard (`SHARD_MERGE`).
- Consider managed options with built-in sharding (for example MongoDB sharded clusters, Citus for PostgreSQL, Vitess for MySQL) over application-level sharding.

## Anti-patterns

- Using a read replica as the only backup.
- Sending all reads to replicas by default, then debugging "my change disappeared" reports.
- Partitioning a table that is not large, or by a key queries do not use.
- Sharding before indexes, query shape, and instance size have been addressed.
- Untested failover, or failover without fencing.
- Failover drills that pause a process instead of partitioning the network.
- Treating a write concern timeout as proof that a write did not happen.
- Replication over TLS that does not verify the certificate, or that falls back to plaintext.

## Security considerations

Replication traffic carries all data: encrypt it in transit and authenticate replicas. Replicas, standbys, and shards hold full copies of regulated data and fall under the same retention, deletion, and access controls. Region choice for replicas is a data-residency decision.

## Performance considerations

Synchronous replication adds commit latency equal to at least one round trip to the standby. Large transactions and backfills increase replica lag. Partition pruning only helps when the partition key is in the query predicate.

## Testing requirements

- Exercise failover in a non-production environment that matches production topology, and measure actual RTO and data loss.
- Test application behavior under replica lag (stale reads) and during failover (connection errors, retries, idempotency).
- For partitioned tables, test inserts at partition boundaries and retention jobs.
- Assert on what the engine did, not on what the client was told: count rows on the promoted node, read the plan's partitions or shards, and look for rollback files.

## AI agent instructions

Do not introduce replicas, partitioning, or sharding without measured evidence and an ADR. When adding replica reads, list which reads tolerate staleness and keep read-after-write paths on the primary. Never describe a replica as a backup.

## Verification checklist

- [ ] RPO and RTO are defined and the replication mode meets them.
- [ ] Failover has been tested end to end, with fencing, within the review period.
- [ ] Replica reads are limited to staleness-tolerant paths, with lag monitored and bounded.
- [ ] Partition or shard keys match query patterns, and plans show pruning or single-shard routing.
- [ ] Replication uses a dedicated identity over verified TLS, and writers refuse read-only nodes.
- [ ] A returning old primary rejoins only as a standby, after `pg_rewind` or a re-clone.

## Evidence

[`examples/database-replication`](../examples/database-replication/README.md) runs 27 tests against throwaway PostgreSQL 19.0 and MongoDB 9.0.8 clusters in Docker (recorded 2026-12-08; also run in CI):

| Claim on this page | Test |
| --- | --- |
| Replication over verified TLS only | `test_the_standby_streams_over_tls`, `test_replication_without_tls_is_refused`, `test_a_primary_whose_certificate_does_not_match_is_refused` |
| Stale replica reads, and waiting for the replayed position | `test_a_lagging_standby_serves_stale_reads_until_it_replays_the_commit` |
| A replica is not a backup | `test_a_replica_copies_a_mistaken_delete` |
| Synchronous commit waits; cancelling leaves it committed | `test_a_synchronous_commit_waits_for_the_standby`, `test_synchronous_commit_returns_once_the_standby_confirms` |
| Asynchronous failover loses acknowledged commits | `test_async_failover_loses_commits_the_client_saw_succeed` |
| Split brain without fencing; a fenced primary returns read-only | `test_without_fencing_the_old_primary_comes_back_writable`, `test_a_fenced_old_primary_rejoins_only_as_a_standby` |
| Pruning, missing partitions, unique keys, retention | the seven tests in `tests/test_pg_partitioning.py` |
| `w: "majority"` survives failover; `w: 1` and timed-out writes are rolled back | `test_a_majority_write_survives_the_loss_of_the_primary`, `test_writes_without_a_majority_are_rolled_back_after_failover` |
| Causal sessions wait instead of reading stale data | `test_a_causal_session_waits_for_a_lagging_secondary_instead_of_reading_stale_data` |
| Shard-key routing, hot shards from increasing keys, uniqueness | the five tests in `tests/test_mongo_sharding.py` |

Eight deliberate bugs (weaker TLS settings, waiting on the received rather than replayed position, a mismatched standby name, a skipped fence, a plan walker that missed child nodes, pausing instead of partitioning, counting through `mongos`) each failed a test. MySQL replication and partitioning, Citus, Vitess, and platform fencing mechanisms are not tested; their statements rest on the cited documentation.

## References

- PostgreSQL 19 documentation, [High availability, load balancing, and replication](https://www.postgresql.org/docs/current/high-availability.html) and [Table partitioning](https://www.postgresql.org/docs/current/ddl-partitioning.html); checked 2026-12-07.
- MySQL 9.7 Reference Manual, [Replication](https://dev.mysql.com/doc/refman/9.7/en/replication.html) and [Partitioning](https://dev.mysql.com/doc/refman/9.7/en/partitioning.html); checked 2026-12-07.
- PostgreSQL 19 documentation, [Log-shipping standby servers](https://www.postgresql.org/docs/current/warm-standby.html) (synchronous replication and `remote_apply`); checked 2026-12-08.
- MongoDB manual, [Replication](https://www.mongodb.com/docs/manual/replication/) and [Sharding](https://www.mongodb.com/docs/manual/sharding/); checked 2026-12-07. Behaviour of MongoDB 9.0.8 for rollbacks, causal sessions, and shard-key uniqueness observed in the example on 2026-12-08.
- [Distributed systems](../01-architecture/distributed-systems.md) in this repository.

## Last reviewed

2026-12-08
