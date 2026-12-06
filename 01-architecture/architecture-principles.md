---
id: architecture.principles
status: draft
owner: Architecture Maintainer
last_reviewed: 2026-12-06
next_review: 2027-12-06
---
# Architecture principles

## Objective

Use these principles to reason about module boundaries, dependencies, abstractions, and change. They are heuristics, not scorecards or rules to maximize independently. Apply them in light of functional requirements, quality attributes, team capability, security, and lifecycle cost. A small application may need fewer layers and interfaces than a long-lived domain platform.

## Decision order

1. Identify required behavior, constraints, data ownership, security boundaries, and measurable quality attributes.
2. Prefer the smallest design that meets those needs and can be changed safely.
3. Add a layer, abstraction, module, framework, or service only when it protects a real boundary or enables a required capability.
4. State the benefit, cost, failure mode, and evidence that would trigger reevaluation.

## Design principles

### SOLID

SOLID is a set of object-design heuristics. It does not require a class-based language, one interface per class, or a particular architecture.

| Principle | Useful application | Counterproductive application |
| --- | --- | --- |
| **Single Responsibility (SRP)** | Keep behavior together when it changes for the same actor or business reason; separate independent change reasons. | Split a cohesive workflow into many tiny classes or interpret “one reason to change” as “one operation per type.” |
| **Open/Closed (OCP)** | Put a stable contract around a variation point with multiple real implementations, such as payment providers or storage adapters. | Build plugin hooks or inheritance trees for hypothetical extensions; stable code still needs intentional change. |
| **Liskov Substitution (LSP)** | Require implementations to honor the observable preconditions, postconditions, errors, and invariants of their contract. | Treat matching method signatures as proof that a subtype is behaviorally compatible. |
| **Interface Segregation (ISP)** | Give clients narrow contracts containing the operations and authority they need. | Create many one-method interfaces that add indirection without separating clients or change. |
| **Dependency Inversion (DIP)** | Let high-level policy define a boundary; make low-level adapters implement it when that boundary protects domain rules or enables replacement/testing. | Invert every dependency mechanically or wrap stable libraries in pass-through interfaces. |

### DRY, KISS, and YAGNI

- **DRY — avoid duplicated knowledge.** Keep one source of truth for a rule that must change consistently, such as a pricing invariant. Do not unify similar-looking code when the business meanings, owners, security policies, or change rates differ. Premature shared abstractions make independent changes harder.
- **KISS — minimize total complexity.** Prefer direct control flow and familiar components while meeting the requirements. A short implementation is not simple if it hides state, failure, authorization, or recovery behavior. “Keep it simple” is not a reason to omit a required security or reliability control.
- **YAGNI — defer unproven capability.** Do not implement speculative features or extension points. Preserve cheap, reversible options when they do not add material cost. Revisit when user evidence, contractual requirements, measured load, or a credible risk makes the capability necessary.

### Separation, cohesion, coupling, and boundaries

- **Separation of concerns:** group responsibilities that need different policies, owners, or reasons for change. A concern may be implemented across multiple layers; separation does not require a separate service.
- **High cohesion:** keep decisions and invariants that change together near one another. Cohesion is about related behavior and knowledge, not file length or number of methods.
- **Low coupling:** reduce dependencies that force unrelated components to change together. Some coupling is necessary; record unavoidable temporal, data, deployment, and organizational coupling at the boundary.
- **Modularity and abstraction boundaries:** define a module by owned behavior and data, then expose a small contract. Hide representation and implementation choices that should be allowed to change. Do not hide a concept that callers need to understand to use it correctly.
- **Explicit dependencies:** make required collaborators, configuration, and side effects visible at construction or at a clear boundary. Avoid service locators, global mutable state, and ambient authority that make behavior difficult to trace. Dependency injection is one technique, not a requirement.
- **Encapsulation:** keep an invariant with the operations that maintain it; expose intent-level operations rather than writable internal state. A public setter or repository API that lets callers bypass the invariant is not encapsulation.
- **Composition over inheritance:** compose behavior when it varies independently or must be assembled from capabilities. Use inheritance for a genuine substitutable relationship with stable behavioral contracts; composition can otherwise create excessive delegation and configuration.

## Architecture fitness functions and evolution

An architectural fitness function is evidence that a property the team cares about still holds as the system changes. It may be automated or manually assessed; examples include a dependency-direction test, tenant-isolation negative test, restore exercise, latency measurement, or review of a regulated change. Define the property, threshold or decision rule, owner, cadence, and failure action. Automate only checks that are objective and repeatable; a green check does not prove properties outside its scope.

Use evolutionary architecture to make guided, incremental changes with feedback. Prefer a sequence of reversible changes over a big-bang rewrite when both meet the need. Record technical debt only when an observed shortcut creates recurring cost or risk; include evidence, affected boundary, owner, impact, and a trigger or target for repayment. Do not label unfamiliar code or a disliked style as debt without evidence.

## Good and bad decisions

- **Good:** Keep a small scheduling product in one modular application, give the scheduling and billing modules explicit contracts, and measure workload and release friction. Extract a module only if independent ownership, scale, reliability, or security requirements justify the network boundary.
- **Bad:** Create a service, database, queue, interface, and plugin API for every noun before usage, ownership, or scaling needs are known. This multiplies deployment, failure, access-control, and testing paths without satisfying a demonstrated requirement.

## AI agent instructions

For each new abstraction or boundary, name the requirement it protects, the simpler alternative, and its operational/test cost. Preserve established architecture unless evidence shows a material problem. Do not treat a principle as a mandate to maximize one quality at the expense of the others.

## References

- [Clean Architecture](https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html) by Robert C. Martin.
- [Hexagonal / Ports and Adapters](https://alistair.cockburn.us/hexagonal-architecture) by Alistair Cockburn.
- [Onion Architecture](https://jeffreypalermo.com/2008/07/the-onion-architecture-part-1/) by Jeffrey Palermo.
- [Architecture styles](https://learn.microsoft.com/en-us/azure/architecture/guide/architecture-styles/) and [cloud design patterns](https://learn.microsoft.com/en-us/azure/architecture/patterns) from the Azure Architecture Center.
- [Evolutionary architecture and fitness functions](https://www.thoughtworks.com/en-gb/insights/articles/fitness-function-driven-development) from Thoughtworks.

## Last reviewed

2026-12-06
