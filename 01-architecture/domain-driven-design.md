---
id: architecture.ddd
status: draft
owner: Architecture Maintainer
last_reviewed: 2026-12-06
next_review: 2027-12-06
---
# Domain-Driven Design

## Objective

Use Domain-Driven Design (DDD) to make software reflect a complex business domain through a shared language, explicit model boundaries, and invariants owned by the code that enforces them. DDD is a modeling and collaboration approach. It does not require microservices, an ORM, event sourcing, or object-oriented languages.

For style selection and broader trade-offs, see [architecture styles](architecture-styles.md); for integration delivery and consistency, see [distributed systems](distributed-systems.md).

## Applicability

Use DDD when domain rules, terms, and lifecycle behavior are complex enough that misunderstanding them creates material product, data, or compliance risk, and domain experts can collaborate with the team. For simple CRUD or data movement, a small explicit model may be clearer and cheaper. Do not manufacture aggregates, events, contexts, or repositories to make a design look “domain driven.”

## Strategic design

### Explore the domain

Identify users, goals, important workflows, business events, policies, data owners, and terms that have different meanings in different conversations. Work with domain experts. Record unresolved terminology and assumptions rather than silently choosing a model. A **core subdomain** is where differentiated business capability may justify sustained modeling investment; a **supporting subdomain** enables that capability without differentiating it; a **generic subdomain** can often use a proven commodity or purchased solution. These classifications are relative to business strategy, not permanent labels, and do not determine service boundaries or team sizes.

### Bounded contexts and ubiquitous language

A **bounded context** is a boundary within which a model and its terms have consistent meaning. Define it around a business capability, language, invariant set, and ownership—not around a database table, framework, or team chart alone. Give each context a small glossary and keep its language consistent in discussions, code, contracts, and tests.

The same real-world word can represent different concepts in different contexts. Do not force a universal model. A bounded context can be a module inside a modular monolith, a separately deployed service, or another owned component. Extracting it as a service adds network, deployment, consistency, and on-call responsibilities; DDD alone does not justify that move.

Useful boundary signals include different definitions or lifecycles for a term; different invariants or data owners; independent change cadence; separate expert/team ownership; and an integration that already translates concepts. None is sufficient alone. Validate a candidate boundary against actual workflows and failure/consistency needs.

### Context maps and integration relationships

Draw the contexts and their dependencies, then state who owns each contract and how translation occurs. Common relationships include partnership, customer/supplier, conformist, shared kernel, published language/open host service, anti-corruption layer, and separate ways when integration is not worth its cost. These names describe collaboration and translation choices; they do not imply a particular transport or deployment.

Prefer an **anti-corruption layer** when an external or legacy model would distort internal domain terms or invariants. Translate at the boundary, preserve source identifiers and error meaning where needed, and measure mapping failures. Keep a shared kernel small and jointly governed; otherwise it creates synchronized change and hidden ownership.

## Tactical design

### Entities and value objects

- An **entity** has identity that remains meaningful as its attributes change. Define identity scope explicitly; an identifier alone does not grant access.
- A **value object** represents a value by its properties, has no independent identity, and should be immutable where practical. Examples include `Money(amount, currency)` and a validated date range.
- Avoid mutable primitives that allow invalid states to cross a boundary. Validate at construction or request parsing and keep domain invariants protected after construction.

### Aggregates and invariants

An **aggregate** is a consistency boundary containing an aggregate root and the state needed to preserve its invariants in a local operation. The root controls state changes. Keep aggregates small enough to load and change predictably; refer to other aggregates by identity and coordinate eventual workflows explicitly.

For each aggregate, document its invariant, transaction boundary, concurrency strategy, and operations that may be retried. Enforce invariants in the domain/application operation and reinforce them with database constraints where appropriate. A database lock, ORM transaction, or aggregate class name does not by itself prove correctness under concurrent requests.

Do not make one aggregate span a whole bounded context. If a business process crosses aggregate boundaries, decide whether it needs an immediate transaction within one data owner or an explicit asynchronous workflow with pending state, idempotency, compensation, and reconciliation.

### Domain services, application services, factories, repositories, and events

- A **domain service** contains domain logic that belongs to the model but does not fit naturally on one entity or value object. Keep it stateless unless state is an explicit domain concept.
- An **application service/use case** coordinates a request: validate the caller and policy, load the needed model, invoke domain behavior, commit through the owning transaction, and return an application result. It should not become a second home for business invariants.
- A **factory** is useful when creation enforces non-trivial invariants or hides a complex choice. A constructor is enough for simple values.
- A **repository** loads and saves aggregate roots through a domain/application-facing contract when that boundary protects the model. Keep query/read models explicit; do not create one generic repository per table.
- A **domain event** records a meaningful fact inside its context, such as `BookingConfirmed`; a row insert is not automatically a domain event. An **integration event** is a versioned external contract published after the owning transaction commits. Translate between them and use an outbox if persistence and publication intent must stay consistent.

## Keep domain behavior independent of infrastructure

Keep framework request models, SQL rows, vendor DTOs, network clients, and secret/configuration access at explicit outer boundaries. Application/domain code should accept meaningful values and ports, enforce business rules, and return domain outcomes; adapters map these to persistence or transport. Use dependency inversion only where it protects a rule, contract, or independently variable implementation. Do not duplicate state between a “domain model” and an ORM model without a reason.

Illustrative pseudocode—not tied to a language or persistence framework:

```text
Booking.confirm(payment_reference):
    require state == HELD
    require hold has not expired
    require payment_reference is valid for this booking
    state = CONFIRMED
    raise BookingConfirmed(booking_id, tenant_id)
```

The HTTP/application boundary authenticates the caller and checks access to the booking; the booking enforces its state transition. A repository adapter loads and saves the aggregate in the owning transaction. The client must not supply the authoritative tenant or role. This separation prevents HTTP or SQL details from becoming the source of the business rule.

## Worked boundary example: appointment booking

Assume a scheduling product has booking, identity, and notification capabilities:

- **Scheduling context:** owns availability, holds, confirmation/cancellation, and the `Booking` aggregate. Its invariant is that a slot cannot be confirmed beyond capacity.
- **Identity context/provider:** owns credentials and verified subject identity. Scheduling consumes a stable subject/tenant identity; it does not copy password or MFA policy into its model.
- **Notification context:** owns delivery preferences and provider-specific formatting. It consumes a `BookingConfirmed` integration event and may retry independently.

The context map is not necessarily a service map. A first version can keep these as modules in one deployable application, use a relational transaction for slot capacity, and enqueue notification intent through an outbox. If later the notification team needs independent release or throughput, extract that consumer with a versioned contract and idempotent processing. Do not split scheduling’s aggregate across services to obtain a diagrammatic boundary.

## Security, privacy, and testing

DDD models business invariants; they do not replace authentication or authorization. Resolve the principal from a trusted identity boundary, authorize each operation and object, derive tenant scope server-side, and avoid placing credentials in domain events. Minimize sensitive fields in event histories because immutable or replayable records complicate correction and deletion.

Test value-object validation and aggregate invariants with focused unit tests; test persistence transaction/concurrency behavior against the selected store; contract-test context integrations; and exercise authorization and tenant isolation at API/job boundaries. A unit test for a domain rule does not prove adapter authorization or cross-context delivery behavior.

## Common failures

- Treating each context as a microservice or every noun as an aggregate.
- Allowing application services, controllers, ORM hooks, or event handlers to mutate state outside the aggregate invariant.
- Sharing one ubiquitous language/database model across domains whose terms or ownership differ.
- Emitting integration events before commit, without versioning, or without replay/deduplication behavior.
- Assuming repository interfaces eliminate transaction, query-cost, or database-specific concerns.

## References

Publication and current guidance pages checked 2026-12-06.

- [Use domain analysis to model microservices](https://learn.microsoft.com/en-us/azure/architecture/microservices/model/domain-analysis) — strategic DDD, bounded contexts, ubiquitous language, and context maps.
- [Use tactical DDD to design microservices](https://learn.microsoft.com/en-us/azure/architecture/microservices/model/tactical-ddd) — aggregates, entities, value objects, domain services, and events. These are examples, not a requirement to use microservices.
- [Designing a DDD-oriented microservice](https://learn.microsoft.com/en-us/dotnet/standard/microservices-architecture/microservice-ddd-cqrs-patterns/ddd-oriented-microservice) and [domain events](https://learn.microsoft.com/en-us/dotnet/architecture/microservices/microservice-ddd-cqrs-patterns/domain-events-design-implementation).
- [Anti-Corruption Layer](https://learn.microsoft.com/en-us/azure/architecture/patterns/anti-corruption-layer) from the Azure Architecture Center.
- Eric Evans, *Domain-Driven Design: Tackling Complexity in the Heart of Software* (Addison-Wesley, 2003).

## Last reviewed

2026-12-06
