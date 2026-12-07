---
id: data.replication-partitioning-and-sharding
status: draft
owner: Data Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Replication, partitioning, and sharding

## Objective

Add availability and scale to a database only when measured need justifies it, and with consistency, failover, and recovery designed in rather than discovered during an incident.

## Scope

Covers replicas for availability and reads, failover, table partitioning, and sharding across nodes. Single-node tuning comes first: see [indexing and query performance](indexing-and-query-performance.md). Consistency models and partition tolerance in general are in [distributed systems](../01-architecture/distributed-systems.md).

## Engineering principles

- **Scale in order of cost.** Fix queries and indexes, then add memory or a larger instance (vertical scaling), then read replicas or caching, then partitioning, and shard last. Each step adds operational cost that a small team pays every day.
- **A replica is not a backup.** Replication copies mistakes (a bad `DELETE`, a corrupt write) within seconds. See [backup, recovery, and retention](backup-recovery-and-retention.md).
- **Every replica read is a consistency decision.** Decide which reads can be stale and by how much.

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
- Fence the old primary during failover so two nodes never accept writes at once (split brain). Use the platform's mechanism; do not script a homemade failover without fencing.
- Monitor replication lag and alert on it; a lagging standby means a larger RPO at failover.
- In MongoDB, use write concern `majority` for data that must survive failover; writes acknowledged by only the primary can be rolled back.

### Reading from replicas

- Route a read to a replica only when the caller tolerates its lag. Read-your-own-writes paths (a page shown right after a save) MUST read from the primary, or wait until the replica has applied the write (for example by comparing log positions or using a session causal-consistency feature).
- Bound acceptable lag and stop routing to a replica that exceeds it.
- Replicas need the same security controls, patching, and access review as the primary.

### Partitioning

- Partition only with a clear key that almost every query and every retention job filters on (usually time). Verify partition pruning in query plans.
- Automate partition creation ahead of time and retention by detaching or dropping old partitions. Test what happens when a row arrives for a partition that does not exist.
- Unique constraints on a partitioned table must include the partition key in PostgreSQL and MySQL. Design keys accordingly.

### Sharding

- Shard only with evidence (measured write throughput, storage, or working-set size beyond the largest practical single node) and an ADR.
- Choose the shard key for high cardinality, even distribution, and query locality. Most queries and every transaction that must be atomic SHOULD hit one shard. Avoid monotonically increasing keys as the only shard key in range-sharded systems; they concentrate writes on one shard.
- Plan resharding, cross-shard queries, global uniqueness, backups that are consistent across shards, and per-shard failover before going live.
- Consider managed options with built-in sharding (for example MongoDB sharded clusters, Citus for PostgreSQL, Vitess for MySQL) over application-level sharding.

## Anti-patterns

- Using a read replica as the only backup.
- Sending all reads to replicas by default, then debugging "my change disappeared" reports.
- Partitioning a table that is not large, or by a key queries do not use.
- Sharding before indexes, query shape, and instance size have been addressed.
- Untested failover, or failover without fencing.

## Security considerations

Replication traffic carries all data: encrypt it in transit and authenticate replicas. Replicas, standbys, and shards hold full copies of regulated data and fall under the same retention, deletion, and access controls. Region choice for replicas is a data-residency decision.

## Performance considerations

Synchronous replication adds commit latency equal to at least one round trip to the standby. Large transactions and backfills increase replica lag. Partition pruning only helps when the partition key is in the query predicate.

## Testing requirements

- Exercise failover in a non-production environment that matches production topology, and measure actual RTO and data loss.
- Test application behavior under replica lag (stale reads) and during failover (connection errors, retries, idempotency).
- For partitioned tables, test inserts at partition boundaries and retention jobs.

## AI agent instructions

Do not introduce replicas, partitioning, or sharding without measured evidence and an ADR. When adding replica reads, list which reads tolerate staleness and keep read-after-write paths on the primary. Never describe a replica as a backup.

## Verification checklist

- [ ] RPO and RTO are defined and the replication mode meets them.
- [ ] Failover has been tested end to end, with fencing, within the review period.
- [ ] Replica reads are limited to staleness-tolerant paths, with lag monitored and bounded.
- [ ] Partition or shard keys match query patterns, and plans show pruning or single-shard routing.

## References

- PostgreSQL 19 documentation, [High availability, load balancing, and replication](https://www.postgresql.org/docs/current/high-availability.html) and [Table partitioning](https://www.postgresql.org/docs/current/ddl-partitioning.html); checked 2026-12-07.
- MySQL 9.7 Reference Manual, [Replication](https://dev.mysql.com/doc/refman/9.7/en/replication.html) and [Partitioning](https://dev.mysql.com/doc/refman/9.7/en/partitioning.html); checked 2026-12-07.
- MongoDB manual, [Replication](https://www.mongodb.com/docs/manual/replication/) and [Sharding](https://www.mongodb.com/docs/manual/sharding/); checked 2026-12-07.
- [Distributed systems](../01-architecture/distributed-systems.md) in this repository.

## Last reviewed

2026-12-07
