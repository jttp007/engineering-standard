---
id: architecture.styles
status: draft
owner: Architecture Maintainer
last_reviewed: 2026-12-06
next_review: 2027-12-06
---
# Architecture styles and selection

## Objective

Choose an architecture style from workload, domain, ownership, quality attributes, and operating capacity. A style is a set of structural constraints, not a product or deployment recipe. Styles can be combined where their boundaries are explicit; combining them also combines their costs. Use the [architecture principles](architecture-principles.md), [system-design method](system-design.md), [DDD standard](domain-driven-design.md), [distributed-systems standard](distributed-systems.md), [API and integration architecture](api-integration-architecture.md), [reference architectures](reference-architectures.md), and [pattern guide](architecture-patterns.md) with this catalog.

Microservices are never the default. A modular monolith is a reasonable starting point when a single deployment meets ownership, scaling, security, and recovery needs. Any style must have an owner, a test strategy, and a migration path.

## Style profiles

Each profile answers the same ten questions: definition, problem, when to use, when to avoid, complexity/operations, security, performance, testing, migration, and a practical example. “Use” and “avoid” are starting criteria; actual workload requirements decide.

### Layered / N-tier

1. **What:** Organizes code into layers such as presentation, application, domain, and data access; “tiers” are separate runtime/deployment units, while layers may remain in one process.
2. **Problem solved:** Gives common responsibilities and dependency direction a recognizable structure.
3. **Use when:** The product has conventional request/response workflows and clear responsibilities that benefit from layer boundaries.
4. **Avoid when:** A change repeatedly crosses every layer, or logical layers are deployed as network tiers without a measurable need.
5. **Complexity and operations:** Easy to explain initially; can create pass-through layers and coordinated releases if boundaries follow technical nouns instead of behavior.
6. **Security:** Keep authentication at an edge and authorization close to protected use cases/data; a UI or service layer is not itself an authorization boundary.
7. **Performance:** In-process calls usually add little cost; extra network tiers add latency and failure points.
8. **Testing:** Unit-test policies and services, then integration-test persistence/transport boundaries; add contract tests for remote tiers.
9. **Migration:** Introduce or correct one boundary at a time; do not split layers into deployments as a mechanical cleanup.
10. **Example:** An HTTP adapter calls an application use case, which enforces an order invariant and uses a persistence adapter.

### Clean Architecture

1. **What:** A dependency rule keeps high-level policies and use cases independent of frameworks, UI, and storage details.
2. **Problem solved:** Reduces framework/data-source coupling around stable domain or application behavior.
3. **Use when:** Core rules are long-lived, independently testable, or need multiple real adapters.
4. **Avoid when:** A small CRUD workflow gains many artificial entities, interactors, and mappings with no changeability benefit.
5. **Complexity and operations:** Boundary interfaces and mapping add build-time and maintenance work; teams must own those abstractions.
6. **Security:** Central use cases can enforce policy consistently, but outer adapters must still authenticate, validate, and authorize every operation.
7. **Performance:** Indirection is usually not the bottleneck; measure serialization, database, and remote-call costs before removing a useful boundary.
8. **Testing:** Test inner policy without infrastructure and test adapters with contract/integration tests.
9. **Migration:** Move one policy or adapter inward/outward at a time while preserving behavior and contracts.
10. **Example:** A framework-neutral `PlaceOrder` use case depends on a domain-facing inventory port; an HTTP handler and SQL adapter implement outer details.

### Hexagonal / Ports and Adapters

1. **What:** An application core communicates with outside actors through purpose-defined ports; adapters translate technologies and protocols to those ports.
2. **Problem solved:** Makes the application independently drivable by UI, batch, tests, or external systems and isolates external contracts.
3. **Use when:** The same capability has multiple real drivers or replaceable external systems.
4. **Avoid when:** Every function is wrapped in a port or one stable adapter is made replaceable only in theory.
5. **Complexity and operations:** Contract design and adapters cost effort; adapter ownership and observability must be clear.
6. **Security:** Authenticate/authorize each driving adapter and validate data at the port; outbound adapters enforce destination, identity, and secret policy.
7. **Performance:** Translation may allocate or serialize; measure at external boundaries and keep in-process ports simple.
8. **Testing:** Exercise core behavior with fakes and test each adapter against its real protocol or a trustworthy contract fixture.
9. **Migration:** Add a new adapter behind an existing port, compare behavior, then retire the old adapter after consumer migration.
10. **Example:** The same booking port is driven by a REST adapter, scheduled batch, and test harness; a payment adapter calls a provider.

### Onion Architecture

1. **What:** Places domain model and policy at the center, with application services and infrastructure in outer rings; dependencies point inward.
2. **Problem solved:** Protects domain rules from persistence and framework decisions.
3. **Use when:** A business application has meaningful invariants and a domain core worth isolating.
4. **Avoid when:** The domain is mostly simple data entry or the ring structure creates mapping layers with no policy value.
5. **Complexity and operations:** Clear layering can become ceremonial; boundary rules and deployment structure are not automatically enforced by the diagram.
6. **Security:** Keep authorization decisions in the use case/domain boundary where policy belongs; outer controllers still reject unauthenticated requests.
7. **Performance:** In-process layers are rarely a reason to weaken boundaries; avoid repeated mapping of large graphs.
8. **Testing:** Test domain invariants directly and infrastructure integration separately.
9. **Migration:** Move domain behavior away from persistence models incrementally; preserve schema and API compatibility during the change.
10. **Example:** A `Subscription` aggregate in the core enforces renewal rules; a repository adapter persists it in PostgreSQL.

### Domain-Driven Design (DDD)

1. **What:** A modeling and collaboration approach that uses strategic boundaries and tactical domain models; it is not a deployment style. See the [DDD standard](domain-driven-design.md).
2. **Problem solved:** Aligns software language, ownership, and invariants with a complex business domain.
3. **Use when:** Rules are complex, terms vary by business context, and domain experts can collaborate with the team.
4. **Avoid when:** CRUD and data transformation dominate, domain access is absent, or a team invents aggregates for ordinary records.
5. **Complexity and operations:** Workshops, model upkeep, and boundary translation require domain and team time; DDD does not require microservices.
6. **Security:** Model authorization, tenant ownership, and sensitive-data policy as explicit use-case/domain constraints, not as trusted UI state.
7. **Performance:** Aggregates should protect consistency boundaries, not become arbitrarily large object graphs or force one transaction for all work.
8. **Testing:** Test invariants and domain behavior independently, then contract-test integrations between contexts.
9. **Migration:** Introduce one bounded context and an anti-corruption layer around legacy terms/data; migrate ownership gradually.
10. **Example:** A “customer” in billing and a “customer” in support have separate models and exchange an agreed contract.

### Modular monolith

1. **What:** One application/deployment with explicit, cohesive modules and controlled dependencies, usually sharing a runtime and often a database.
2. **Problem solved:** Combines simple deployment and local transactions with internal ownership boundaries.
3. **Use when:** One team or coordinated team can release together and a single failure/scale boundary meets requirements.
4. **Avoid when:** Separate teams require genuine independent release, failure isolation, data sovereignty, or independently scaled capacity that the process cannot satisfy.
5. **Complexity and operations:** Lowest common deployment overhead of the listed application styles, but module rules need tests and ownership to prevent a “big ball of mud.”
6. **Security:** Enforce module-level authorization and data ownership; shared process/database privileges mean modules are not a hard security boundary.
7. **Performance:** In-process calls and local transactions are efficient; a shared runtime can create resource contention and shared blast radius.
8. **Testing:** Unit-test modules, integration-test their contracts, and add architecture checks for forbidden imports/cycles and cross-module data access.
9. **Migration:** Extract only a boundary with evidence; define data ownership, contracts, rollout, and compatibility before adding a network hop.
10. **Example:** Catalog, orders, and billing modules use explicit application APIs and one relational database; the order module owns its tables.

### Microservices

1. **What:** Independently deployable services organized around business capabilities, communicating over network contracts and owning their data.
2. **Problem solved:** Enables independent team delivery, scaling, technology choices, or failure/security isolation where those needs are real.
3. **Use when:** Boundaries and ownership are stable, independent operations matter, and the organization can run distributed systems.
4. **Avoid when:** The split follows technical layers/tables, domain boundaries are unclear, or a small team cannot operate the extra services.
5. **Complexity and operations:** Adds network failure, discovery, deployment, observability, incident coordination, versioning, data replication, and on-call load.
6. **Security:** Requires service identity, least privilege, per-object authorization, secret rotation, network controls, and independent data access policies.
7. **Performance:** Enables targeted scaling, but adds network latency, serialization, fan-out, and tail-latency amplification.
8. **Testing:** Combine service-unit, contract, integration, failure-injection, and end-to-end tests; local mocks alone miss network behavior.
9. **Migration:** Use a strangler path, explicit data ownership, expand/migrate/contract contracts, and rollback per extracted capability.
10. **Example:** A mature shipping team owns a deployable shipping service and database, publishes versioned delivery events, and operates its own SLO.

### Service-Oriented Architecture (SOA)

1. **What:** A system integrates reusable business services through explicit contracts; implementations may be coarse-grained and share enterprise integration infrastructure.
2. **Problem solved:** Coordinates capabilities across heterogeneous systems and organizations.
3. **Use when:** Multiple products must integrate governed, long-lived business capabilities and shared service ownership is funded.
4. **Avoid when:** A centralized bus or shared schema becomes a hidden global dependency, or a small application needs only local modules.
5. **Complexity and operations:** Registry, integration, version governance, and centralized platform ownership can simplify reuse but become bottlenecks.
6. **Security:** Broker/gateway policy is not a substitute for end-to-end identity, operation authorization, tenant/data scoping, and audit.
7. **Performance:** Mediation and transformation add hops; shared platforms can create throughput and availability bottlenecks.
8. **Testing:** Contract-test service consumers and providers, plus integration/failure tests for broker, transformations, and policy.
9. **Migration:** Retire consumers and contracts in stages; avoid changing shared schemas without compatibility windows.
10. **Example:** HR, payroll, and identity systems exchange governed employee-change contracts through an owned integration platform.

### Event-Driven Architecture (EDA)

1. **What:** Producers emit events describing facts or triggers; consumers process them asynchronously through channels or a broker.
2. **Problem solved:** Supports temporal decoupling, fan-out, stream processing, and durable background work.
3. **Use when:** Consumers can process later and independently, and eventual consistency is acceptable and visible to users.
4. **Avoid when:** A synchronous decision or immediate invariant is required and a queue would only hide the dependency.
5. **Complexity and operations:** Requires broker capacity, replay/retention, ordering, schema ownership, consumer lag, retries, dead-letter review, and reconciliation.
6. **Security:** Authenticate publishers/consumers, authorize topics and tenant data, validate schemas, and protect payloads/retention from overexposure.
7. **Performance:** Buffers bursts and scales consumers but adds end-to-end delay, backlog, and poison-message risk.
8. **Testing:** Test producer contracts, consumer idempotency, duplicates, reordering, lag, poison messages, replay, and broker outage.
9. **Migration:** Introduce event versions and dual-read/write plans; backfill/replay with deduplication and an auditable cutover.
10. **Example:** An order transaction writes an outbox event; inventory and email consumers process it independently and update status asynchronously.

### Serverless / function-oriented

1. **What:** Managed execution starts functions or tasks in response to requests, schedules, or events; the provider manages much of the runtime fleet.
2. **Problem solved:** Reduces server management for discrete, bursty, or event-triggered workloads.
3. **Use when:** Work fits supported execution, networking, state, concurrency, and duration limits and managed services meet compliance needs.
4. **Avoid when:** Work is long-lived, latency-sensitive to cold starts, stateful in-process, highly specialized, or uneconomic at steady high utilization.
5. **Complexity and operations:** Fleet management falls, but service composition, quotas, observability, local simulation, and vendor-specific deployment rise.
6. **Security:** Use per-function identity and least privilege, validate triggers, bound event payloads, protect secrets, and restrict egress.
7. **Performance:** Autoscaling can absorb bursts; cold starts, concurrency limits, downstream saturation, and throttling shape latency.
8. **Testing:** Unit-test handlers, contract-test events, and verify deployment/runtime behavior with provider-supported integration tests.
9. **Migration:** Extract stateless, bounded work first; preserve idempotency and contracts and plan for provider-specific state/integration changes.
10. **Example:** A scheduled function reconciles yesterday’s records and emits a report event to a managed delivery service.

### CQRS

1. **What:** Separates command handling that changes state from query paths optimized to read state; storage models may or may not differ.
2. **Problem solved:** Addresses materially different read/write scale, query shape, or authorization needs.
3. **Use when:** Measurements or domain workflows show one model cannot serve both paths effectively.
4. **Avoid when:** A normal transactional model is adequate or projections introduce unexplained staleness.
5. **Complexity and operations:** Adds read-model maintenance, projection lag, rebuild/reconciliation, and possibly two stores.
6. **Security:** Enforce authorization at both command and query paths; projections must not leak fields or cross tenant boundaries.
7. **Performance:** Can optimize reads independently but adds write propagation delay and storage/compute duplication.
8. **Testing:** Verify command invariants, projection correctness, lag behavior, rebuilds, and consistency expectations.
9. **Migration:** Add a projection beside current reads, compare results, then move selected consumers with rollback.
10. **Example:** A transactional order model feeds a denormalized account history for read-heavy reporting.

### Event Sourcing

1. **What:** Stores accepted state changes as an append-only event sequence from which current state and projections are derived.
2. **Problem solved:** Preserves domain history and supports temporal queries/replay where that history is a core requirement.
3. **Use when:** Audit/reconstruction needs justify event schema, replay, retention, and projection ownership.
4. **Avoid when:** A conventional audit log or change history suffices; do not adopt it as a generic backup or compliance checkbox.
5. **Complexity and operations:** Event versioning, snapshots, replay safety, projection rebuild, retention, correction, and incident recovery are ongoing costs.
6. **Security:** Immutable history complicates erasure and correction; minimize personal data, restrict replay/admin access, and define cryptographic/retention policy.
7. **Performance:** Appends are simple; rebuilding or querying historical state may require snapshots and projections.
8. **Testing:** Test event evolution, deterministic replay, duplicate handling, projection recovery, and compatibility with stored histories.
9. **Migration:** Convert current state to a verified baseline event/snapshot and reconcile before making the log authoritative.
10. **Example:** A financial ledger records immutable debit/credit events and derives a balance projection with reconciliation controls.

### Pipeline / dataflow

1. **What:** Processes data through ordered stages, each transforming or routing a stream/batch.
2. **Problem solved:** Makes repeatable transformation, validation, enrichment, and fan-out explicit.
3. **Use when:** Work naturally decomposes into stable stages with measurable inputs/outputs.
4. **Avoid when:** A rich transactional workflow needs shared mutable state or stages cannot be isolated meaningfully.
5. **Complexity and operations:** Stage orchestration, backpressure, state checkpoints, schema, retries, and partial-output cleanup must be owned.
6. **Security:** Validate data at ingress and each trust transition; protect intermediate storage and ensure sensitive fields do not leak to downstream stages.
7. **Performance:** Enables streaming/parallel stages but slow stages create backlogs and buffering costs.
8. **Testing:** Test stage contracts, malformed data, replay/checkpoint, load/backpressure, and end-to-end output.
9. **Migration:** Replace one stage at a time behind a stable schema and compare outputs before switching.
10. **Example:** A nightly pipeline validates a file, normalizes rows, enriches approved reference data, and writes a reconciled result.

### Plugin architecture

1. **What:** A host discovers and invokes modules through a versioned extension contract.
2. **Problem solved:** Lets separately developed features extend a stable host or supports runtime-selected integrations.
3. **Use when:** Independent extensions are a product requirement and the host can maintain a durable compatibility/security contract.
4. **Avoid when:** Only one implementation exists or a configuration switch/simple adapter would suffice.
5. **Complexity and operations:** Adds discovery, lifecycle, version compatibility, dependency conflicts, support matrix, and failure isolation.
6. **Security:** Treat plugins as untrusted code unless sandboxed; enforce signing/provenance, permissions, secret access, and update/revocation policy.
7. **Performance:** Dynamic loading and cross-process isolation cost resources; measure startup and invocation overhead.
8. **Testing:** Contract-test versions, malicious/malformed plugins, isolation boundaries, load/unload, and host failure behavior.
9. **Migration:** Version the extension API with compatibility periods and a safe disable/rollback mechanism.
10. **Example:** A desktop tool loads signed format converters through a restricted API, not arbitrary code with full user authority.

### Multi-tenant architecture

1. **What:** One system serves multiple customer/tenant identities with an explicit data and resource isolation model.
2. **Problem solved:** Shares infrastructure and product operations while preserving tenant-scoped access and service obligations.
3. **Use when:** Shared operation has a clear cost/product benefit and the threat model accepts a tested isolation profile.
4. **Avoid when:** Regulation, contract, residency, noisy-neighbor, or compromise requirements demand stronger isolation than the chosen profile provides.
5. **Complexity and operations:** Tenant lifecycle, migration, quotas, noisy-neighbor controls, support access, deletion, and region placement add ongoing work.
6. **Security:** Resolve tenant from verified identity/server-side policy; scope every query/cache/job/export; test cross-tenant negatives; database-per-tenant is not automatically sufficient.
7. **Performance:** Shared pools improve utilization but can create noisy neighbors; dedicated stores/isolation increase cost and placement overhead.
8. **Testing:** Test object/function-level tenant authorization across APIs, asynchronous jobs, search, cache, exports, and admin paths.
9. **Migration:** Move tenants with reconciliation, consistent authorization, backfill, rollback, and explicit isolation-level transitions.
10. **Example:** A shared relational schema uses tenant keys and database-enforced row policy where supported, plus an application-level isolation test suite.

### Distributed systems

1. **What:** Components on separate processes/nodes coordinate over networks where delay, loss, duplication, reordering, and partial failure are normal possibilities. See the [distributed-systems standard](distributed-systems.md).
2. **Problem solved:** Allows independent fault/scale/ownership domains or geographic distribution when requirements need them.
3. **Use when:** Explicit scale, availability, latency, isolation, or organizational constraints require process/network distribution.
4. **Avoid when:** A local transaction and one deployment meet the need; distribution is not a synonym for modern architecture.
5. **Complexity and operations:** Adds discovery, coordination, partition handling, clocks, retries, telemetry, rollout, and incident diagnosis.
6. **Security:** Every boundary needs authenticated identity, least privilege, protected transport, and object/data authorization.
7. **Performance:** Parallelism can increase capacity, but network latency and coordination increase tail latency and limit throughput.
8. **Testing:** Inject delay, loss, duplicate/reordered messages, node failure, partitions, overload, and recovery; ordinary unit tests are insufficient.
9. **Migration:** Separate a domain boundary and its data owner first; add a network contract and operational readiness before extracting deployment.
10. **Example:** Two owned services exchange a versioned event with at-least-once delivery; consumers deduplicate and expose processing state.

## Cross-style cautions

- DDD is a modeling approach, not a synonym for microservices. A bounded context can live inside a modular monolith.
- CQRS does not require event sourcing; event sourcing does not require microservices.
- A message broker does not make a workflow reliable unless publication, processing, retry, ordering, idempotency, and reconciliation are designed.
- Logical layers do not require separate network tiers. Every network hop introduces latency, identity, failure, and deployment obligations.
- No style guarantees a quality attribute by name alone. Verify the actual property against the implementation and operational environment.

## References

Publication and current guidance pages checked 2026-12-06; dynamic cloud documentation should be rechecked at design time.

- [Azure architecture styles](https://learn.microsoft.com/en-us/azure/architecture/guide/architecture-styles/) and [cloud adoption architecture planning](https://learn.microsoft.com/en-us/azure/cloud-adoption-framework/cloud-native/plan-cloud-native-solutions).
- [AWS Well-Architected Framework](https://docs.aws.amazon.com/wellarchitected/latest/framework/), updated 2026-11-16, and [Google Cloud Well-Architected Framework](https://docs.cloud.google.com/docs/get-started/well-architected-framework).
- [CNCF Cloud Native Definition](https://www.cncf.io/wp-content/uploads/2020/08/CNCF-Webinar-_-Delivering-Cloud-Native-Application-and-Infrastructure-Management.pdf).
- Original [Clean Architecture](https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html), [Hexagonal Architecture](https://alistair.cockburn.us/hexagonal-architecture), and [Onion Architecture](https://jeffreypalermo.com/2008/07/the-onion-architecture-part-1/) references.
- [DDD domain analysis](https://learn.microsoft.com/en-us/azure/architecture/microservices/model/domain-analysis) and [tactical DDD](https://learn.microsoft.com/en-us/azure/architecture/microservices/model/tactical-ddd) are Microsoft implementation guidance, not mandatory deployment prescriptions.

## Last reviewed

2026-12-06
