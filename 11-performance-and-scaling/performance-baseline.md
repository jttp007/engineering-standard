---
id: performance.baseline
status: draft
owner: Performance Engineering
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Performance and scaling baseline

## Objective

Meet user and system budgets with measured, proportionate design.

## Requirements

Define workload shape, concurrency, latency percentiles, throughput, freshness, and cost constraints. Measure representative user paths and service boundaries before optimizing. Establish budgets for browser, API, database, queue, memory, CPU, and storage where they affect outcomes.

Profile with production-like data and environment; protect sensitive data. Identify the bottleneck before changing architecture. Benchmark before and after using repeatable workload and confidence-aware comparison. Avoid optimizations that violate correctness, consistency, security, or maintainability budgets.

## Scaling

Prefer stateless compute where practical and externalize durable state. Scale horizontally only when the service and dependencies support concurrent instances. Bound request work, payload sizes, threads, memory, connections, and queues. Apply backpressure and rate limits before overload becomes cascading failure.

Use caches when data ownership, freshness, invalidation, eviction, stampede, and outage behavior are defined. A cache must not silently become a correctness dependency unless it is an intentional durable store. Add read replicas or partitioning only after measured database bottlenecks and consistency requirements are understood.

Capacity planning should include growth, peak and burst shape, failure of one unit, dependency quotas, and headroom. Define degradation behavior and prioritize critical workflows under pressure.

## AI agent instructions

Ask for evidence or gather safe measurements before recommending architectural complexity. State workload assumptions and performance acceptance criteria.

## References

- Google SRE book, handling overload: https://sre.google/sre-book/handling-overload/
- Web Vitals: https://web.dev/articles/vitals

## Last reviewed

2026-12-05
