---
id: architecture.distributed-systems
status: draft
owner: Architecture Maintainer
last_reviewed: 2026-12-06
next_review: 2027-12-06
---
# Distributed systems

## Objective

Make the correctness, user-visible, and operational consequences of networked components explicit. A distributed deployment has partial failures: one component may be unreachable while another continues, and a timeout cannot establish whether a remote side effect occurred. Distribution is a requirement-driven cost, not a default architecture upgrade.

For system alternatives, see [architecture styles](architecture-styles.md); for DDD boundaries that may or may not become services, see [Domain-Driven Design](domain-driven-design.md).

## Failure model and system boundaries

For every process/network boundary, identify owners, identity, data, deadlines, retry behavior, resource limits, failure response, telemetry, and recovery. Treat delay, loss, duplication, reordering, overload, process restart, stale discovery data, and partition as expected cases. A health check or failure detector is a hint based on a timeout or observation; it can suspect a slow or partitioned process that is still doing work.

Use explicit client-visible states for asynchronous work (accepted, pending, completed, failed, needs attention). Define which operations may proceed during a partition and what reconciliation or compensation follows. A fallback that serves stale or incomplete data is a product decision with freshness and safety boundaries, not an automatic reliability improvement.

## Consistency and CAP

Choose the consistency guarantee for each data invariant and query, then state what users observe during replication lag or a network partition.

| Model / guarantee | Meaning and suitable use | Operational consequence |
| --- | --- | --- |
| Linearizability | Each operation appears to take effect at one point between invocation and response, respecting real-time order. Use for invariants where a stale decision is unsafe and the store supports the guarantee. | Coordination can increase latency or reject/unavailable requests when quorum or a dependency is unreachable. |
| Serializability | Concurrent transactions have an outcome equivalent to some serial transaction order. It does not, by itself, promise the wall-clock real-time order required by linearizability. | Conflicts, retries, locks, and transaction duration affect throughput; test the selected database’s actual isolation behavior. |
| Snapshot / repeatable-read style | A transaction reads from a defined snapshot; exact guarantees vary by database. | Long transactions may see older state or hold resources; write skew and phantom behavior are product-specific. |
| Causal / session guarantees | Preserve causally related updates or a client’s read-your-writes/monotonic view where supported. | Session tokens, version vectors, or routing may be needed; other clients can observe different progress. |
| Eventual consistency | Replicas/projections converge if updates stop and all accepted updates are eventually delivered/applied; it does not specify a fixed convergence time. | Expose staleness, duplicate/conflicting writes, projection lag, and repair behavior. |

**CAP is not “pick any two” as a general design recipe.** In the Gilbert–Lynch model for a replicated read/write service, when a network partition occurs, a system cannot guarantee both linearizable consistency and availability for every request. It may reject or delay operations to protect consistency, or answer on separated sides and reconcile later. Outside a partition, CAP does not claim that a system must always sacrifice one property. Latency/consistency decisions also arise without a partition and need workload-specific analysis.

## Local transactions, outbox, and sagas

Keep an invariant in one data owner and one local ACID transaction when possible. Avoid holding a transaction open during network calls. If a successful state change must cause an event, write the state change and an outbox record atomically; a publisher sends committed outbox entries and marks/checkpoints progress. A crash between publish and checkpoint can cause a duplicate, so consumers must be idempotent. Monitor backlog, poison records, and publish age.

For a workflow across owners, define a **saga** as a sequence of local transactions with explicit state, timeouts, retries, and compensating business actions. Compensation may fail and may not restore the exact prior world; it is not distributed rollback. Persist workflow progress, expose pending/failure state, and provide authorized operator recovery/reconciliation.

An inbox/deduplication record can be committed with a consumer’s state change so redelivery does not repeat the business effect. Choose a stable idempotency key and retention horizon that covers the replay/retry window. A key alone does not resolve two different requests that happen to share a key; define payload mismatch behavior.

## Message delivery and event contracts

| Delivery behavior | What it guarantees | Design response |
| --- | --- | --- |
| At-most-once | A message/effect is not repeated by the configured mechanism, but it may be lost. | Appropriate only when loss is acceptable or recoverable from another source. |
| At-least-once | A message is retried until the configured acknowledgment/retention conditions; duplicates are possible. | Make consumer effects idempotent, acknowledge after durable processing, and monitor retries/lag. |
| Exactly-once within a defined boundary | A specific broker or transaction can atomically record a scoped sequence of inputs/outputs under its stated assumptions. | Name that boundary. Do not claim arbitrary external database/API side effects occur exactly once without a shared transactional mechanism or deduplication protocol. |

For each event contract, define producer and owner, semantic meaning, identifier, schema/version policy, partition/key and ordering needs, size limits, PII classification, retention, replay, and compatibility. Include correlation/causation identifiers for tracing, but do not use timestamps as a total ordering guarantee. Deliver only fields consumers need; validate tenant and authorization context rather than trusting a message field to grant access.

Plan for duplicates, reordering, schema evolution, delayed consumers, replay, and dead-letter handling. A dead-letter queue is an investigation/recovery state, not silent disposal: alert, assign an owner, preserve diagnostic context safely, correct the cause, and replay with idempotency or explicitly resolve the item.

## Time, failure detection, service discovery, and consensus

- **Clocks:** machines’ wall clocks can drift and jump. Use monotonic clocks for elapsed durations, UTC wall time for human/audit timestamps, explicit uncertainty where ordering matters, and version/sequence/causality mechanisms for state order. Do not use a timestamp as a fencing token or assume synchronized wall clocks prove event order.
- **Failure detection:** timeouts trade detection speed against false suspicion. Treat “unhealthy” as a control decision; avoid deleting state or taking ownership solely because one probe timed out.
- **Service discovery:** DNS, registries, and control planes return time-varying endpoints. Clients must handle stale endpoints, endpoint rotation, authentication changes, and bounded connection/drain behavior. Discovery is not authorization.
- **Consensus:** consensus protocols let processes agree on a value/log under a stated model (for example, crash faults and quorum assumptions). They require coordination and have safety/liveness limits during communication failures. Use a maintained datastore/control plane unless implementing consensus is itself the product and expertise is available; crash-fault consensus is not Byzantine agreement.
- **Distributed locks:** prefer a database uniqueness/transaction or single owner when it satisfies the invariant. If a lease/lock is necessary, define ownership, expiry, renewal, partitions, and recovery; use monotonically increasing fencing tokens that the protected resource validates to reject stale holders. A lock service’s TTL alone cannot stop an expired client from continuing a delayed write to an unaware resource.

## Timeouts, retries, circuit breakers, bulkheads, and backpressure

Set an end-to-end deadline and propagate the remaining budget across calls. Choose per-call timeouts from measured downstream behavior and user latency objectives. Cancellation must stop or bound spawned work where possible; a client timeout does not cancel remote effects automatically.

Retry only known transient failures and only when the operation is safe to repeat or has a verified idempotency mechanism. Bound attempts and total time; use exponential backoff with jitter; avoid retries at every layer. Retry storms can turn a small failure into overload. A circuit breaker can fail fast during sustained trouble, a bulkhead can reserve capacity across dependencies, and load shedding can reject work before resource exhaustion. Each adds states and configuration that must be observed and tested.

Bound queues and worker concurrency. When arrivals exceed service capacity, define whether to reject, shed, defer, or degrade; expose queue age/lag, saturation, and rejection. Queueing without a bound converts immediate load shedding into memory/storage exhaustion and latency debt.

## Architectural decision consequences

| Decision | Consequence that must be made explicit |
| --- | --- |
| Synchronous call vs asynchronous message | Sync offers an immediate result but couples availability and tail latency; async requires pending state, replay, idempotency, and operational queue ownership. |
| Stronger consistency vs availability during partition | Stronger consistency can reject/queue work without quorum; accepting writes on both sides can create conflicts and reconciliation. Name the affected operations. |
| Shared transaction vs saga | A local transaction has simpler atomicity within one owner; a saga has visible intermediate states, compensation, and repair work. |
| At-least-once vs at-most-once | At-least-once shifts cost to deduplication/reprocessing; at-most-once accepts loss unless independently recoverable. |
| More replicas/regions vs single region | May improve failure-domain coverage but adds coordination, data residency, failover, cost, and restore/consistency obligations. |

Quantify workload, user-visible latency, availability/recovery objectives, data loss tolerance, and cost before selecting a distributed mechanism. No style or broker label guarantees a business-level SLO.

## Verification and operations

Test the properties users and operators depend on: duplicate and out-of-order messages; consumer crash before/after commit/ack; publisher crash at outbox boundaries; delayed dependency and partitions; stale discovery; retry exhaustion; clock jump; saturated pools/queues; recovery, replay, and reconciliation. Use deterministic simulation or fault injection where the stack supports it. Run destructive tests only in an authorized isolated environment.

Monitor request deadlines, dependency errors/latency, retry and breaker state, queue depth/age, duplicate and dead-letter counts, outbox lag, saga state, reconciliation backlog, and resource saturation. Assign owners/runbooks and test recovery. Metrics without thresholds and actions do not establish operability.

## References

Foundational papers and current vendor guidance checked 2026-12-06; vendor behavior must be verified for the selected product/version.

- Gilbert and Lynch, [“Brewer’s conjecture and the feasibility of consistent, available, partition-tolerant web services”](https://groups.csail.mit.edu/tds/papers/Gilbert/Brewer2.pdf), *SIGACT News* 33(2), 2002.
- Lamport, [“Time, Clocks, and the Ordering of Events in a Distributed System”](https://lamport.org/pubs/time-clocks.pdf), 1978.
- Ongaro and Ousterhout, [“In Search of an Understandable Consensus Algorithm”](https://www.usenix.org/conference/atc14/technical-sessions/presentation/ongaro), USENIX ATC 2014.
- Chandra and Toueg, [“Unreliable Failure Detectors for Reliable Distributed Systems”](https://ecommons.cornell.edu/entities/publication/7948ff49-7263-49f8-a29b-d062e7cbb240), 1996.
- [AWS Builders’ Library: Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/).
- [Google SRE: Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/) and [Handling Overload](https://sre.google/sre-book/handling-overload/).
- [Azure Saga pattern](https://learn.microsoft.com/en-us/azure/architecture/reference-architectures/saga/saga) and [Transactional Outbox](https://learn.microsoft.com/en-us/azure/architecture/databases/guide/transactional-outbox-cosmos) (the latter describes a Cosmos DB implementation).
- [Kafka delivery semantics](https://docs.confluent.io/kafka/design/delivery-semantics.html), which documents Kafka-specific guarantees and their scope.

## Last reviewed

2026-12-06
