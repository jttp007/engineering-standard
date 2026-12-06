---
id: architecture.system-design
status: draft
owner: Architecture Maintainer
last_reviewed: 2026-12-05
next_review: 2027-12-05
---
# System design

## Objective

Translate user needs and constraints into a system that can be operated, changed, and verified.

## Scope

New systems, significant feature boundaries, cross-cutting changes, and architecture reviews.

## Requirements

Start with users, critical workflows, data classification, external dependencies, trust boundaries, and explicit constraints. Define measurable quality attributes where they change design: availability, latency percentiles, throughput, durability, recovery time and point objectives, privacy, cost, and accessibility.

Model components and ownership before selecting deployment units. Make synchronous and asynchronous paths, state ownership, failure domains, and data flows visible. Define API and event contracts, identity boundaries, transaction boundaries, and migration strategy. Record architecture decisions that are costly to reverse.

Prefer the simplest topology that meets measured or required constraints. Begin with a modular monolith when ownership, deployment, and scale do not require distribution. Split services when a clear boundary, independent delivery or scaling need, or isolation requirement justifies network and operations costs.

## Recommended practices

- Sketch a context and container view; add component or sequence diagrams for a consequential flow.
- Budget end-to-end latency across calls and queues; use explicit deadlines and bounded resource pools.
- Identify single points of failure, overload behavior, degraded mode, and recovery path.
- Keep data ownership clear. Avoid shared writable databases across independently deployable services without an explicit consistency and migration contract.
- Use evolutionary architecture: establish guardrails and fitness checks for properties that must persist.
- Reassess decisions when load, team ownership, data sensitivity, or recovery obligations change.

## Technical debt and evolutionary architecture

Record debt when a known shortcut creates recurring delivery, security, reliability, or maintenance cost. Describe the affected boundary, evidence, risk, owner, and trigger or target date. Prioritize by expected impact and cost to address; do not label every disliked design as debt. Use architecture fitness checks only for important properties that need to stay true as the system changes.

## Anti-patterns

Premature microservices; one giant shared database with hidden coupling; architecture diagrams without ownership or failure behavior; unbounded queues; retry storms; global mutable state; overbuilt abstractions before requirements exist.

## Security and production considerations

Include authentication and authorization flows, secret and key boundaries, data minimization, audit needs, network segmentation, backup, restore, monitoring, rollout, and rollback in the design. Architecture is incomplete if no one can explain how it fails or recovers.

## AI agent instructions

Inspect the current architecture and decisions before proposing replacement. State assumptions and trade-offs. Use [architecture patterns](architecture-patterns.md) for pattern selection and the [ADR template](../17-templates/architecture-decision-record.md) for consequential choices.

## Verification checklist

- [ ] Requirements and quality attributes are explicit and measurable
- [ ] Components, data ownership, and trust boundaries are identified
- [ ] Failure, overload, rollout, migration, and recovery are designed
- [ ] Complexity and operational ownership are justified
- [ ] Decision records and diagrams are updated when needed

## References

- NIST Secure Software Development Framework: https://csrc.nist.gov/pubs/sp/800/218/final
- C4 model: https://c4model.com/
- ADR community guidance: https://adr.github.io/

## Last reviewed

2026-12-05
