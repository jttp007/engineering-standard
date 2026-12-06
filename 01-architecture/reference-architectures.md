---
id: architecture.reference-architectures
status: draft
owner: Architecture Maintainer
last_reviewed: 2026-12-06
next_review: 2027-12-06
---
# Reference architectures

## Objective

Provide small, reviewable starting points that make ownership, trust, data flow, and failure visible. These are illustrative patterns, not deployment prescriptions or production-ready blueprints. Select concrete services, controls, and sizing only after requirements, threat model, provider limits, and operational ownership are known.

Apply the [security architecture baseline](../06-security/security-baseline.md), [authentication](../06-security/authentication.md), [authorization](../06-security/authorization.md), and [threat-modeling method](../06-security/threat-modeling.md) to the chosen system and deployment.

## A. Tenant-aware modular monolith with background work

### Diagram

```mermaid
flowchart LR
    subgraph Clients[Untrusted client boundary]
        U[Browser or API client]
    end
    subgraph Edge[Public edge boundary]
        EDGE[Ingress or API edge]
    end
    subgraph PrivateApp[Private application boundary]
        APP[Application artifact: stateless API process]
        MOD[Feature modules with explicit interfaces]
        RELAY[Outbox relay process]
        WORKER[Worker process from same application artifact]
    end
    subgraph DataPlane[Restricted persistence and queue boundary]
        DB[(Relational database: module-owned tables, tenant-scoped rows, audit, outbox)]
        Q[Durable job or message queue]
    end
    subgraph ExternalTrust[External identity and provider boundary]
        IDP[Identity provider]
        EXT[Email or partner provider]
    end
    U -->|HTTPS| EDGE
    EDGE -->|bounded request| APP
    APP -->|OIDC token validation or introspection| IDP
    APP -->|authorize action and object, derive tenant scope| MOD
    MOD -->|single local transaction| DB
    DB -->|committed outbox records| RELAY
    RELAY -->|publish, duplicates possible| Q
    Q -->|at-least-once delivery| WORKER
    WORKER -->|authorize job scope, call owning module| MOD
    WORKER -->|bounded outbound call| EXT
    APP -.->|metrics, traces, redacted logs| OBS[Operations telemetry]
    RELAY -.-> OBS
    WORKER -.-> OBS
```

### Responsibilities and data flow

- **Ingress/edge:** terminates or forwards TLS according to deployment, applies request-size and connection bounds, routes traffic, and may apply coarse abuse controls. It does not make object-level business authorization decisions.
- **API process:** authenticates requests using the chosen identity integration, validates input, resolves a trusted principal and tenant scope, applies application authorization, and calls module interfaces. Keep it stateless where possible so replicas can be replaced.
- **Feature modules:** own business behavior and their tables/contracts. Other modules use explicit interfaces or published events; do not let every module write every table. A module boundary does not require a separate process.
- **Relational database:** stores module-owned state and enforces appropriate constraints. The business mutation, audit intent, and outbox record that must agree are committed in one local transaction where they share an owner and database.
- **Outbox relay and queue:** publish committed intent and buffer work. A crash after publish but before checkpoint may duplicate a message; consumers must be idempotent. Alert on oldest-item age, backlog, publish failure, and poison work.
- **Worker:** runs bounded background jobs from the same deployable artifact, often as a distinct process/replica with its own concurrency and resource limits. It reuses module behavior rather than bypassing domain rules. Validate job origin, principal/tenant scope, and current authorization where required.
- **Identity provider and external provider:** are separate trust boundaries. Validate issuer, audience, signature/key rotation, expiry, and required claims. Use narrow credentials for outbound work and treat provider timeouts/rate limits as normal failures.
- **Telemetry:** records request/job correlation, safe outcome and timing, saturation, queue age, and audit events. Redact credentials and sensitive payloads; use a separate durable audit/security sink if tamper evidence, separation of duties, or retention demands exceed the application database.

Example request flow: client submits a booking request; API verifies the caller and derives tenant scope from trusted identity/membership; a module checks booking policy and capacity; the database transaction writes the booking and audit/outbox intent; API returns the durable result; relay publishes notification work; worker sends the notification and records a deduplicated outcome. If the response is lost after commit, the client retries with an idempotency key and receives the recorded outcome.

### Trust, tenant, and authorization boundaries

Treat client input, forwarded headers, queue payloads, and tenant IDs as untrusted. Accept identity only from the configured authentication boundary. Authorize action and object for every request; derive tenant scope server-side from verified identity and membership. Scope all reads, writes, unique constraints, and background jobs to tenant where relevant. Use composite tenant keys and database row-level security as defense in depth when the chosen database and connection/session model are tested correctly. Neither a tenant ID column nor RLS alone establishes authorization.

Keep the database and queue on private, authenticated paths. Use distinct service identities and least-privilege credentials; do not share a broad administrator credential between API and worker. Record sensitive actions in an audit trail with actor, tenant, action, target, timestamp, outcome, and correlation reference, while excluding secrets and unnecessary personal data.

### Data, deployment, scaling, and trade-offs

The logical modules share a deployable application boundary and may share one relational cluster, while each module owns its schema/tables and write rules. Use a single transaction only for invariants under the same data owner. For reporting, a read model or replica is an option only after its staleness and query ownership are explicit. Keep migrations backward-compatible across rolling application instances.

Deploy edge, stateless API replicas, relational storage, queue, and worker replicas through the selected platform. API and worker can scale independently as processes from the same artifact, but coordinate release compatibility and database migrations. Scale from measured CPU, connection/pool saturation, latency, database wait, queue depth/age, and provider rate limits. Database vertical scaling/read replicas may be simpler before sharding; sharding adds tenant placement, migrations, hot-key, backup, and cross-shard query costs.

This design limits early operational overhead and keeps local invariants straightforward. Its trade-offs include shared release cadence, possible contention in a shared database, module-boundary discipline, and a common application blast radius. Split a module into a service only when independent change/scale, ownership, isolation, or regulatory boundary needs justify network and on-call cost.

Implementation choices are requirement-dependent: use a relational engine whose constraint, isolation, backup, and restore behavior meet the invariants; select managed or self-operated hosting based on data, cost, skills, and recovery needs; use a standards-based identity provider such as OIDC for external identity; and choose a database-backed job table or durable broker according to scheduling, retry, fan-out, retention, and throughput requirements.

### Failure and verification

| Failure | Expected handling |
| --- | --- |
| Identity provider unavailable | Define cached-key behavior and accepted token lifetime; reject unverifiable credentials safely. Do not silently bypass authentication. |
| Database unavailable or commit outcome uncertain | Bound wait; return a safe retryable error; use idempotency lookup to resolve an uncertain response. Exercise backup/restore and recovery objectives. |
| Queue unavailable or relay behind | Keep committed outbox rows; alert on age/capacity; bound write growth and define operator recovery. Do not claim job completion before durable acceptance. |
| Duplicate or poison job | Inbox/idempotency record with the business effect; bounded retry; dead-letter with restricted access, alert, diagnosis, and controlled replay. |
| Worker/provider timeout | Use deadline and bounded backoff; retain job state; prevent retry storm and duplicate external side effect where provider supports idempotency. |
| Cross-tenant query or forged job | Deny by default; test object/tenant authorization in API and worker paths, including direct identifiers and replayed messages. |

Test module invariants and database constraints, transaction/concurrency behavior, tenant isolation, authorization failures, migration compatibility, idempotent retries, outbox relay crash windows, poison/replay, provider outages, and backup restore. Run contract and representative load tests; validate actual identity, network, queue retention, secret rotation, and alert configuration in deployment environments.

## B. Multiple services with asynchronous order processing

### Diagram

```mermaid
flowchart LR
    subgraph Public[Untrusted client and public edge]
        C[Client]
        EDGE[API edge]
        C -->|HTTPS, request key| EDGE
    end
    subgraph OrderBoundary[Orders service ownership boundary]
        ORD[Orders service: API and workflow coordinator]
        ODB[(Orders database)]
        OR[Orders outbox relay]
        ORD -->|local transaction: pending order plus outbox| ODB
        ODB --> OR
        ORD -->|commit status plus outbox| ODB
    end
    subgraph InventoryBoundary[Inventory ownership boundary]
        INV[Inventory service]
        IDB[(Inventory database)]
        INV -->|inventory plus inbox/outbox transaction| IDB
    end
    subgraph BillingBoundary[Billing ownership boundary]
        BILL[Billing service]
        BDB[(Billing database)]
        BILL -->|payment result plus inbox/outbox transaction| BDB
    end
    subgraph BrokerBoundary[Broker retention and delivery boundary]
        BUS[Broker and optional schema registry]
        DLQ[Dead-letter and quarantine]
    end
    subgraph ExternalActors[External identity and operations boundary]
        IDP[Identity provider]
        OPS[Restricted operator recovery]
    end
    EDGE --> ORD
    ORD -->|identity validation and authorization| IDP
    OR -->|publish OrderPlaced| BUS
    BUS -->|at-least-once| INV
    INV -->|publish InventoryReserved or InventoryRejected| BUS
    BUS -->|InventoryReserved, at-least-once| BILL
    BILL -->|publish PaymentAuthorized or PaymentDeclined| BUS
    BUS -->|workflow result| ORD
    BUS --> DLQ
    DLQ --> OPS
    OPS -->|authorized replay after correction| BUS
    ORD -.-> OBS[Metrics, traces, logs, audit]
    INV -.-> OBS
    BILL -.-> OBS
    BUS -.-> OBS
```

This is one possible saga choreography/orchestration arrangement: the Orders service owns customer-facing order state and coordinates the workflow; Inventory and Billing own their state and emit results. A different workflow engine or choreography can be appropriate, but there must be one documented owner for workflow state, timeout, compensation, and recovery.

### Responsibilities and message flow

1. Client submits a create-order command with a stable idempotency key. Orders authenticates/authorizes, validates tenant and business rules, and commits a pending order plus outbox event atomically. It returns an accepted/pending state only after durable commit.
2. Orders relay publishes versioned OrderPlaced. Broker delivery is normally treated as at-least-once; relay checkpoint loss can produce duplicates.
3. Inventory validates contract and tenant context, deduplicates by event ID, reserves stock in its own local transaction, and stores its inbox marker and result outbox atomically. It emits InventoryReserved or InventoryRejected.
4. Billing processes only after the defined inventory/workflow condition, authorizes a payment using its own bounded provider interaction and idempotency strategy, then emits PaymentAuthorized or PaymentDeclined.
5. Orders consumes results idempotently, transitions its order state, and emits customer-visible status. If a step fails or times out, workflow policy determines retry, compensation (for example, release reservation or void/refund payment where supported), manual review, or terminal failure. Compensation is a new business action and can itself fail.

### Trust boundaries, ownership, contracts, and operations

Each service owns its database and writes its own state. Other services do not query or update its tables directly. The broker is a transport and retention boundary, not a shared database or authorization authority. Every service authenticates its caller/broker identity, validates schema/version, enforces its own action/object/tenant policy, and limits payload, rate, and work. Tenant and correlation context in an event supports routing and audit but must not grant access by itself.

Each service records relevant security and business actions with actor/service identity, tenant, event or request correlation, target, timestamp, and outcome, while excluding credentials and unnecessary personal data. Centralize or protect audit records to meet retention and separation-of-duty requirements.

Specify event ID, order ID, tenant scope, schema version, semantic meaning, producer, partition key, ordering scope, PII classification, retention, replay, and compatibility. Prefer a stable aggregate key when per-order ordering is required, while recognizing that ordering is commonly limited to one partition/key. Monitor consumer lag, oldest message age, retry rates, duplicate detection, DLQ count/age, saga duration, compensation outcomes, and provider latency. Trace with correlation/causation identifiers; avoid sensitive or high-cardinality labels.

Service options include independently deployable containers or managed runtimes; HTTP/gRPC for bounded synchronous calls; and a managed or self-operated durable broker for asynchronous events. Select by ownership, throughput, latency, retention, ordering, ecosystem, data residency, operations skills, and failure model. A schema registry can enforce selected compatibility rules but does not replace semantic review. Keep deployment and technology choices explicit in an ADR.

This design supports independent release and scale and limits direct database coupling. It adds service discovery/identity, network failure, eventual consistency, schema/version governance, distributed tracing, per-service on-call, broker operations, reconciliation, and deployment coordination. Use it when those benefits solve stated requirements and the organization can operate the boundaries.

### Failure and verification

| Failure | Expected handling |
| --- | --- |
| Outbox publish repeats | Consumer inbox/deduplication and business update share a local transaction; duplicate event produces no second business effect. |
| Consumer unavailable or broker partitioned | Durable bounded retention, lag alarms, backpressure, and documented user-visible pending state; define capacity and recovery before backlog exhausts storage. |
| Event schema is incompatible | Reject/quarantine safely, alert contract owner, keep old/new versions compatible during rollout, and replay only after consumer repair. |
| Inventory reservation succeeds but reply is lost | Redelivery returns the recorded result; workflow timeout queries/reconciles state instead of blindly reserving again. |
| Payment succeeds but confirmation is lost | Reconcile provider outcome by stable provider idempotency/reference; define void/refund/manual handling and never assume timeout means no charge. |
| Saga step permanently fails | Persist workflow state; apply justified compensation or manual resolution; expose pending/failed state and audit operator action. |
| DLQ grows or contains sensitive content | Alert with owner and age; restrict access and retention; minimize payloads; diagnose, correct, then replay or explicitly resolve. |

Test contract compatibility, consumer idempotency under duplicate/reordered delivery, transaction/outbox/inbox crash windows, per-key ordering assumptions, provider timeout and reconciliation, saga timeout/compensation failure, authorization and tenant isolation, DLQ recovery, broker outage/backpressure, and end-to-end traces. Use a disposable broker/database environment for integration tests and controlled fault injection; do not infer production failover from unit tests.

## Use and adaptation

For a small application, start with design A and omit components not required by the workload. Do not add a broker solely to make the diagram asynchronous; a durable database-backed job table may be sufficient. Adopt design B only when independent ownership, scaling, availability isolation, or compliance boundaries outweigh its distributed operational cost. In either case, map the actual security standards, threat model, data classification, RTO/RPO, and platform limits before deployment.

## References

- [C4 model](https://c4model.com/)
- [Azure architecture styles](https://learn.microsoft.com/en-us/azure/architecture/guide/architecture-styles/)
- [AWS Well-Architected Framework](https://docs.aws.amazon.com/wellarchitected/latest/framework/)
- [Google Cloud Well-Architected Framework](https://docs.cloud.google.com/docs/get-started/well-architected-framework)
- [Transactional outbox pattern](https://learn.microsoft.com/en-us/azure/architecture/databases/guide/transactional-outbox-cosmos) — Cosmos DB-specific implementation guidance; the general pattern still depends on the selected store's transaction model.
- [Saga pattern](https://learn.microsoft.com/en-us/azure/architecture/reference-architectures/saga/saga)

## Last reviewed

2026-12-06
