---
id: performance.baseline
status: draft
owner: Performance Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Performance and scaling baseline

## Objective

Meet user and system performance objectives with measured, proportionate design: know the workload, measure before optimizing, keep enough capacity for peaks and failures, and scale only the parts that need it. This page is the entry point for the performance section: it states the baseline every service meets and routes to the detailed standards.

## Scope

Applies to every service, job, and user interface with latency, throughput, freshness, or cost objectives. It covers workload definition, performance objectives and budgets, measurement and load testing, optimization, scaling and caching, and capacity. Detailed rules live in the pages listed under [Where the rules are](#where-the-rules-are).

## Current context (checked 2026-12-07)

- Load-testing tools distinguish open and closed workload models; Grafana k6 (v2.4.x documentation) implements the open model with its arrival-rate executors and names coordinated omission as the problem the closed model causes ([measuring performance](measuring-performance.md)).
- Prometheus recommends native histograms over classic histograms and summaries, and summary quantiles cannot be aggregated across instances.
- OpenTelemetry Profiles reached public alpha in March 2026; continuous profiling is becoming a standard signal but is not yet recommended for critical production use.

## Engineering principles

- **Measure first.** Identify the bottleneck with profiles and saturation data before changing code or architecture.
- **Distributions, not averages.** Objectives and reports use percentiles from histograms, with counts.
- **Proportionate design.** Add caches, replicas, partitions, or new services only when measurements show the need and the consistency and operational costs are understood.
- **Correctness first.** No optimization may break correctness, consistency, security, or maintainability budgets.

## Requirements

1. **Workload definition.** Each service documents its workload: operations and their mix, arrival pattern and peak rates, payload and data sizes, concurrency, freshness needs, and growth ([capacity planning](capacity-planning.md)).
2. **Objectives and budgets.** Latency objectives are percentiles tied to SLOs ([SLOs and alerting](../12-reliability-and-sre/slos-and-alerting.md)); budgets exist where they affect outcomes (browser bytes and Core Web Vitals, API latency per dependency, database query time, queue age, memory, CPU, storage, and cost).
3. **Measurement.** Latency is recorded in histograms and aggregated by merging them; load tests state their workload model, use an open model for request-driven services, and report achieved rates; benchmarks use a harness, enough interleaved runs, and a statistical comparison ([measuring performance](measuring-performance.md)).
4. **Profiling before optimizing.** Optimizations are justified by a profile or saturation evidence with production-like data, and verified by a before-and-after measurement. Sensitive data in profiles and dumps is protected.
5. **Bounded work.** Requests, payload sizes, threads, memory, connections, and queues are bounded; overload is shed early rather than allowed to cascade ([overload and graceful degradation](../12-reliability-and-sre/overload-and-degradation.md)).
6. **Stateless scaling.** Compute is stateless where practical, with durable state in stores designed for it; horizontal scaling is used only where the service and its dependencies support concurrent instances, and scalability is measured at several sizes before relying on it.
7. **Caches with defined behavior.** A cache has an owner and defined freshness, invalidation, eviction, stampede protection, and behavior when the cache is down. It does not silently become a correctness dependency unless it is designed as a durable store.
8. **Data-tier scaling on evidence.** Read replicas, partitioning, and sharding are added only after a measured database bottleneck, with their consistency effects understood ([indexing and query performance](../05-databases/indexing-and-query-performance.md)).
9. **Capacity.** Capacity meets forecast peaks below a stated utilization ceiling, survives the loss of an instance or zone, respects dependency quotas and connection limits, and is reviewed at least quarterly ([capacity planning](capacity-planning.md)).
10. **Regression control.** Key benchmarks and load-test results are tracked per release, and significant regressions above an agreed threshold block the release or are accepted explicitly by the owner.

## Where the rules are

| Topic | Standard | Tested example |
| --- | --- | --- |
| Percentiles, histograms, load testing, coordinated omission, benchmarks, profiling | [Measuring performance](measuring-performance.md) | [`examples/performance`](../examples/performance/README.md) (`perf/histogram.py`, `perf/loadgen.py`, `perf/compare.py`) |
| Demand, headroom, redundancy, scaling limits, quotas, autoscaling, cost | [Capacity planning](capacity-planning.md) | [`examples/performance`](../examples/performance/README.md) (`perf/queueing.py`, `perf/usl.py`) |
| Overload, load shedding, degradation | [Overload and graceful degradation](../12-reliability-and-sre/overload-and-degradation.md) | [`examples/reliability`](../examples/reliability/README.md) |
| Latency SLOs and alerting | [SLOs and alerting](../12-reliability-and-sre/slos-and-alerting.md) | [`examples/reliability`](../examples/reliability/README.md) |
| Browser performance and Core Web Vitals | [Rendering and performance](../03-frontend/rendering-and-performance.md) | [`examples/frontend-vite`](../examples/frontend-vite/README.md) |
| Query plans and indexes | [Indexing and query performance](../05-databases/indexing-and-query-performance.md) | [`examples/database-engines`](../examples/database-engines/README.md) |
| Client timeouts and retries | [Timeouts, retries, and load balancing](../09-networking/timeouts-retries-and-load-balancing.md) | [`examples/networking`](../examples/networking/README.md) |

## Recommended practices

- Keep a one-page performance summary per service: workload, objectives, measured unit capacity, current headroom, known bottlenecks, and the last load-test result.
- Run the same reference load test on every release candidate so results are comparable over time.
- Prefer removing work (fewer calls, smaller payloads, better queries) over adding infrastructure.

## Anti-patterns

- Optimizing without a profile; adopting microservices, caches, or sharding for performance without a measured bottleneck.
- Average-latency targets; averaged percentiles; closed-model load tests of public services.
- Unbounded queues, pools, payloads, or autoscaling.
- Caches that hide correctness bugs or take the service down when they fail.

## Security considerations

Performance work must not weaken security: do not cache personalized or authorized responses in shared caches without keys that separate users, do not remove validation or authorization checks for speed, and protect profiles, heap dumps, and load-test data, which can contain secrets or personal data. Load tests run only against systems you are authorized to test.

## Performance considerations

This section is about performance; the main trade-offs are with correctness, cost, and operability. Record each optimization's measured benefit and its cost in complexity, so it can be removed when no longer needed.

## Testing requirements

- Benchmarks and load tests as described in [measuring performance](measuring-performance.md), with results stored per release.
- Capacity and scaling tests as described in [capacity planning](capacity-planning.md).
- The tests in the [performance example](../examples/performance/README.md) for in-house measurement and capacity code.

## AI agent instructions

Ask for evidence or gather safe measurements before recommending architectural complexity. State workload assumptions and performance acceptance criteria. Do not claim an improvement without before-and-after measurements and a statistical comparison, and do not run load tests against systems you have not been authorized to test.

## Verification checklist

- [ ] Workload documented with peaks, mix, and growth.
- [ ] Percentile objectives tied to SLOs; budgets where they matter.
- [ ] Histograms merged, not percentiles averaged; load tests use the right workload model.
- [ ] Optimizations backed by profiles and before-and-after measurements.
- [ ] Work, queues, pools, and payloads bounded; overload shed early.
- [ ] Caches with defined freshness, invalidation, and failure behavior.
- [ ] Capacity meets peaks below a ceiling with redundancy; reviewed quarterly.
- [ ] Regressions tracked per release.

## References

- [Google SRE book: Handling Overload](https://sre.google/sre-book/handling-overload/)
- [Grafana k6: open and closed models](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/open-vs-closed/) (checked 2026-12-07)
- [Prometheus: histograms and summaries](https://prometheus.io/docs/practices/histograms/) (checked 2026-12-07)
- [Brendan Gregg: the USE method](https://www.brendangregg.com/usemethod.html)
- [Web Vitals](https://web.dev/articles/vitals)

## Last reviewed

2026-12-07. Rewritten as the section's entry page, with detailed standards in [measuring performance](measuring-performance.md) and [capacity planning](capacity-planning.md). Review again with those pages.
