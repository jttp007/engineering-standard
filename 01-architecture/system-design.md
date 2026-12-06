---
id: architecture.system-design
status: draft
owner: Architecture Maintainer
last_reviewed: 2026-12-06
next_review: 2027-12-06
---
# System design

## Objective

Turn a user problem, constraints, and evidence into a system boundary and evolution plan that can be built, operated, and verified. Use the smallest amount of design ceremony that controls the actual risk: a small CRUD feature may need a short boundary/data-flow sketch; a regulated, high-volume, or safety-critical system needs explicit evidence and specialist review.

## Scope

Use this method for a new system, a significant feature that crosses boundaries, a material data or deployment change, or an architecture review. For a routine change inside an understood boundary, inspect the existing design and use the relevant project protocol without creating a new architecture package.

## Repeatable design workflow

1. **Frame the problem.** Identify users, stakeholders, goals, critical workflows, business outcomes, in-scope and out-of-scope behavior, and the cost of failure. Separate observed facts from assumptions and open questions.
2. **Specify functional behavior.** List key commands, queries, state transitions, permissions, external interactions, data lifecycle, and user-visible asynchronous states. Include abuse and failure cases, not just the happy path.
3. **Set quality attributes.** For each important attribute, state the scenario, workload, measurement boundary, target or constraint, time window, and evidence source. Record who accepts the target. Avoid generic “fast”, “highly available”, or “scalable” claims.
4. **Inspect the current system.** Read applicable instructions, architecture diagrams, ADRs, contracts, deployment configuration, data stores, security controls, runbooks, and observed telemetry. Preserve established boundaries unless requirements or evidence justify a change.
5. **Map data and trust.** Classify data; name the authoritative owner and writer for each important entity; identify identity, tenant, network, and privilege boundaries; show where validation and authorization occur. See the [security architecture baseline](../06-security/security-baseline.md), [authentication](../06-security/authentication.md), [authorization](../06-security/authorization.md), and [threat modeling](../06-security/threat-modeling.md).
6. **Draw the smallest useful model.** Show users, external systems, deployable units, modules, data stores, synchronous calls, asynchronous messages, ownership, and important failure boundaries. Add a sequence or state diagram when timing, concurrency, or workflow is the difficult part.
7. **Compare viable alternatives.** Include the current architecture and a simpler option. Compare consequences against the named requirements: data consistency, coupling, independent change/scale, blast radius, team ownership, delivery speed, recovery, security, staffing, and cost. A familiar pattern is not a requirement.
8. **Choose data and communication contracts.** State transaction and consistency boundaries, retention, migration, versioning, idempotency, and error behavior. Use the [distributed-systems standard](distributed-systems.md) and [API and integration architecture](api-integration-architecture.md) when network or message boundaries are involved.
9. **Analyze workload and bottlenecks.** Estimate order of magnitude from explicit assumptions; identify the resource or dependency most likely to limit throughput or latency; decide what measurement or experiment will confirm the model.
10. **Design for operation and failure.** Define deadlines, bounded queues/pools, retry and overload behavior, degraded modes, health/readiness, telemetry, alerts, support owner, backup/restore, recovery, rollout, and rollback. Do not promise an SLO that has no measurement or operating owner.
11. **Plan evolution and cost.** Record migration steps, compatibility windows, backfill/dual-read/write risks, decommission criteria, expected fixed and usage costs, and the signal that would justify a later topology change. Prefer a reversible first step when evidence is uncertain.
12. **Record and verify.** Write an ADR for consequential or costly-to-reverse decisions. Convert each critical requirement and risk into a test, load experiment, security check, operational exercise, or explicitly owned follow-up. Update diagrams and contracts with implementation.

## Requirements and quality attributes

Use concrete scenarios. A quality-attribute statement should identify the stimulus, context, expected response, and measurement. Targets are product and service decisions; this page does not set universal thresholds.

| Attribute | Define and measure |
| --- | --- |
| Availability | Which user operation is available, at what boundary, over which window, under which planned/unplanned exclusions, and how failed or degraded responses count. State dependencies and maintenance policy. |
| Reliability and recovery | Failure cases, durability, recovery time objective (RTO), recovery point objective (RPO), reconciliation, and the test or exercise that demonstrates recovery. |
| Latency | End-to-end user operation and dependency budget; percentile and time window; warm/cold path; queueing; timeout behavior. Averages alone can hide tail latency. |
| Throughput and capacity | Sustained and burst request/message rates; read/write mix; concurrency; payload and fan-out; queue drain time; growth horizon; headroom assumptions and bottleneck. |
| Scalability | Which resource or dimension grows, expected growth and time horizon, maximum acceptable cost/latency, and the measured trigger for scaling or partitioning. |
| Data volume | Records or events per time, average and maximum payload, indexes/metadata, retention, replicas, backups, and deletion/compaction policy. Separate raw logical size from provisioned storage. |
| Security and privacy | Assets, principals, tenant boundaries, threat assumptions, data minimization, audit needs, retention/deletion, and required controls/evidence. |
| Operability | Ownership, deployment frequency, on-call model, observability, safe rollout, restore, incident response, and support skill constraints. |
| Cost | Provider-independent resource model where possible; fixed baseline and usage drivers; traffic/storage/egress/retention assumptions; reliability and support costs; and cost owner. Compare like-for-like workload and failure assumptions. |

Keep product requirements, legal/contractual constraints, measured facts, and estimates separate. If a target is unknown, record the owner and decision date instead of inventing a number. Availability, latency, and recovery targets must be compatible with the budget and dependency capabilities.

## Workload estimation example

This is a sizing method, not a production capacity claim. Assume an appointment service accepts 20,000 bookings per day. The busiest ten hours contain the traffic; each booking produces about 12 API operations across reads and writes; the peak hour is six times the busy-period average. Assume an average stored booking record of 2 KiB and a three-year retention requirement.

- Daily API operations: 20,000 bookings/day × 12 operations/booking = 240,000 operations/day.
- Busy-period average: 240,000 / (10 × 3,600 seconds) ≈ 6.7 operations/second.
- Estimated peak: 6.7 × 6 ≈ 40 operations/second. This estimate excludes retries, background work, and other endpoints; measure those separately and validate the peak factor from product or telemetry evidence.
- Raw booking data: 20,000 × 2 KiB = 40,000 KiB ≈ 39.1 MiB/day; over 1,095 days this is about 41.8 GiB (roughly 42 GiB). This excludes indexes, audit records, replicas, backups, event history, and storage-engine overhead. Measure encoded row size and retention effects before provisioning.
- At 40 operations/second and an assumed 300 ms service time, Little’s Law gives roughly 12 in-flight operations at that boundary (rate × time). This is a concurrency estimate, not a worker count; queueing, tail latency, pools, and downstream limits still require measurement.

Write down units and rounding, vary uncertain assumptions, and load-test a representative workload. If the design decision changes only at a much larger value, use that threshold as a trigger to revisit rather than prematurely building for it.

## Boundaries, ownership, and flows

For each component, state its responsibility, owner, data it may write, contracts it exposes, caller identity, resource limits, failure behavior, and deployment/runtime lifecycle. Use a context map for domain language boundaries and a container/component view for deployment and code responsibilities; they are related but not interchangeable.

| Flow | Questions to answer |
| --- | --- |
| Synchronous request | Who authenticates and authorizes? What is the deadline? Which writes are atomic? Can the caller retry safely? What happens if the response is lost after commit? |
| Asynchronous command/event | Who owns the contract and ordering key? When is acceptance durable? Can delivery duplicate or reorder? How are schema changes, poison messages, replay, and tenant context handled? |
| Data read | Which system is authoritative? Is the result stale or projected? What freshness does the user need? How is tenant/object access enforced at the read boundary? |
| External dependency | What is the dependency’s failure and rate-limit behavior? What data crosses the boundary? Is there a fallback, cache, circuit breaker, or manual path, and what are its correctness limits? |

## Failure, security, and capacity analysis

For each critical workflow, enumerate dependency timeout/unavailability, partial success, duplicate request/message, overload, stale data, invalid or malicious input, credential expiry, deployment failure, and data loss/corruption where applicable. Record impact, detection, containment, recovery or compensation, and a verification method. Include cross-tenant access and confused-deputy paths in multi-tenant designs.

Bound resource use at every ingress and queue: request/payload size, query complexity, concurrency, connection pools, queue depth/age, retries, and retention. Retries need a deadline, retryable-error definition, attempt budget, backoff/jitter, and idempotent effect. A cache or replica is not a substitute for an explicitly chosen consistency model.

Review data flows against information classification. Minimize sensitive fields in logs/events, protect secrets and key material, enforce authorization for each object/action, and ensure background jobs and service identities receive the narrowest useful scope. Where controls depend on infrastructure configuration, state how that configuration is checked.

## Architecture trade-offs and examples

| Decision | Good reasoning | Weak reasoning |
| --- | --- | --- |
| Deployment topology | Keep a modular monolith because one team and one release cadence own the invariants; isolate background workers as separately scalable processes from the same code/artifact only when queue load or resource isolation justifies it. Record extraction triggers. | “We expect to grow, so start with many services.” Growth is not a boundary, workload, or operating model. |
| Consistency | Keep inventory reservation and its invariant in the owning database transaction; use a pending state and saga when an order workflow crosses owners and acceptably completes asynchronously. Define timeout, compensation, and user-visible state. | “The broker makes the workflow atomic.” Broker delivery does not make independent databases commit together. |
| Technology | Select a relational database because constraints, transactions, query needs, team operation, and recovery fit measured requirements; verify with a representative schema and workload. | “NoSQL scales better” without access pattern, consistency, capacity, or operational evidence. |
| Scaling | Measure CPU, database wait, pool saturation, queue age, and tail latency; scale or optimize the demonstrated bottleneck. | Add caching, sharding, or a new database before identifying the limiting resource. |

Use an ADR for the decision and alternatives; the [ADR standard](architecture-decision-records.md) explains when. Use [reference architectures](reference-architectures.md) as starting points, not copyable universal blueprints.

## Verification and review

- Trace each critical workflow from actor to data owner and back, including failure and authorization outcomes.
- Validate estimates with measured telemetry, representative fixtures, load tests, and provider/database limits; report environment and uncertainty.
- Test transaction isolation and concurrent invariants at the selected store, plus duplicate and delayed message handling where relevant.
- Exercise degraded behavior, timeout budgets, overload controls, backup restore, and rollback at a scope that matches risk.
- Review API/event compatibility, tenant isolation, sensitive-data paths, and required audit evidence with the relevant specialists.
- Ensure every important target has an owner, a measurement, and a response when missed.

## AI agent instructions

Before a significant implementation, use the [universal agent protocol](../15-ai-agent-protocols/universal-agent-protocol.md) and inspect existing instructions, code, deployment, data owners, and ADRs. State assumptions and unknowns. Do not add a service, database, queue, framework, or pattern without tying it to a requirement and comparing simpler options. The architecture-specific protocol will add a focused design sequence for this workflow.

## References

- [AWS Well-Architected Framework](https://docs.aws.amazon.com/wellarchitected/latest/framework/)
- [Azure Well-Architected Framework](https://learn.microsoft.com/en-us/azure/well-architected/)
- [Google Cloud Well-Architected Framework](https://docs.cloud.google.com/architecture/framework)
- [C4 model](https://c4model.com/)
- [Thoughtworks: fitness function-driven development](https://www.thoughtworks.com/en-gb/insights/articles/fitness-function-driven-development)
- [Google SRE: Addressing cascading failures](https://sre.google/sre-book/addressing-cascading-failures/)

Cloud frameworks are provider-authored guidance and should be applied to their relevant services and operating models. The sizing and workflow advice here is a method, not a guarantee of capacity or an industry benchmark.

## Last reviewed

2026-12-06
