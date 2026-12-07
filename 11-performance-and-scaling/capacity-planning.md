---
id: performance.capacity-planning
status: draft
owner: Performance Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Capacity planning

## Objective

Have enough capacity to meet the service's objectives at peak demand, through the loss of a failure domain and the next period of growth, without paying for capacity nobody uses, and decide early enough that the capacity can actually be obtained.

## Scope

Covers demand forecasting, peak and burst shape, capacity per unit from measurement, utilization ceilings and headroom, redundancy for instance and zone loss, scaling limits, dependency quotas, lead times, autoscaling, cost, and capacity reviews. How to measure is in [measuring performance](measuring-performance.md); what to do when demand still exceeds capacity is in [overload and graceful degradation](../12-reliability-and-sre/overload-and-degradation.md); the [performance baseline](performance-baseline.md) is the entry page for this section.

## Current context (checked 2026-12-07)

- **Capacity is best measured in resources.** Google's SRE book (Handling Overload) recommends measuring capacity in available resources, usually CPU, rather than in queries per second, because the cost of a query changes as code and traffic change.
- **Scalability has a peak, and it can be predicted.** The Universal Scalability Law models throughput with a contention term (a ceiling of 1/sigma times one worker) and a coherency term that makes throughput fall past a peak. Gunther, Puglia, and Tomasette (ACM Queue, 2015) show that the peak of a large cluster can be predicted from small-cluster measurements, and argue that the goal is to remove the peak, not describe it more precisely. The R `usl` package now fits the model by nonlinear regression, which does not need a single-worker measurement.
- **Queueing sets the headroom.** For any queue, waiting grows without bound as utilization approaches 100 %; with one server and random arrivals the mean wait is utilization ÷ (1 − utilization) service times, 9 at 90 % and 99 at 99 %. This is why capacity plans set a utilization ceiling below 100 %.

## Engineering principles

- **Plan for the peak, not the average.** Users arrive in bursts, at the same time of day, and all at once after a marketing email.
- **Measured capacity, not theoretical capacity.** The capacity of an instance is the highest load at which it still meets its latency objective, found by load testing.
- **Losing a failure domain is a normal day.** The plan holds when an instance, a zone, or a deployment's worth of capacity is gone.
- **Every system has a component that does not scale.** Find it before the growth does.

## Requirements

1. **Demand model.** For each service, record the peak arrival rate per operation from production metrics over at least the last several months (the busiest minute, not the daily average), its daily, weekly, and seasonal pattern, the burst ratio between the busiest second and the busiest minute, and a growth forecast with its uncertainty. Add planned events (launches, campaigns, migrations, batch jobs) with their expected load.
2. **Capacity per unit from load tests.** Find each unit's capacity (an instance, a pod, a database node) by load testing it to the knee where its latency objective is no longer met, with the production mix of requests. Express it in resource terms (for example CPU-seconds per request by operation) so the plan survives changes in the request mix.
3. **Utilization ceiling.** Plan for the forecast peak at a stated utilization ceiling below the knee, justified by the latency objective and the burstiness of arrivals, and record it as a fraction of the measured knee with its reason (for example, 70 % because the busiest second is 1.4 times the busiest minute's average). Use queueing estimates as a lower bound on waiting and confirm with a load test.
4. **Redundancy.** Capacity meets the peak with the largest planned failure domain lost: one instance at least (N+1), one availability zone for zonal services (with Z zones, each zone carries at least 1/(Z − 1) of the peak), and the capacity taken out of service during a deployment.
5. **Scaling limits.** Identify the parts that do not scale horizontally (a database primary, a single partition or hot key, a global lock, a leader, a third-party rate limit) and their measured limits. Measure throughput at several sizes and fit a scalability model to find where adding instances stops helping; never plan past the predicted peak.
6. **Dependency limits and quotas.** Record cloud quotas, provider and API rate limits, database connection limits (instances × pool size, plus administration and migration connections, must stay under the server's maximum), license limits, and address space, and keep each within the plan at peak with the same redundancy.
7. **Lead times.** Know how long each kind of capacity takes to obtain (autoscaling: minutes; quota increases: days; reservations, hardware, or a database resize: weeks) and set review triggers early enough to act before the forecast reaches the limit.
8. **Autoscaling with limits.** Scale on a signal that rises before saturation (in-flight requests, queue depth, or CPU), add capacity quickly and remove it slowly, keep a minimum that covers the redundancy rule, and cap the maximum below dependency limits. Test scaling up under load. Autoscaling complements load shedding; it does not replace it.
9. **Cost.** Record the cost per unit of demand (for example per thousand requests), right-size from measured utilization, use commitments or reservations for steady baseline load, and keep budget alerts ([hosting and edge](../08-infrastructure/hosting-and-edge.md), [cloud platforms](../14-technology-standards/infrastructure/cloud-platforms.md)).
10. **Reviews.** Review the plan at least quarterly and before known peaks: compare the forecast with what happened, check headroom, quotas, and lead times, and record decisions and owners.

## Recommended practices

- Use Little's law to sanity-check every pool size: concurrency = arrival rate × time in the system (1,000 requests per second at 20 ms each keep 20 workers busy on average).
- Prefer one larger shared pool to several small ones when isolation is not needed: at the same utilization it queues far less. Isolate (bulkheads) where a noisy tenant or dependency must not affect others, and accept the extra capacity that costs.
- Keep a short capacity model in version control next to the service: inputs (peak, growth, cost per request), measured unit capacity, ceilings, and the resulting counts, so changes are reviewable.
- Load test a production-sized slice before large events; rehearse a zone loss at peak where the platform allows it.
- Track the "time to exhaustion" of each limit (quota, storage, connections) on a dashboard.

## Implementation examples

The tested [performance example](../examples/performance/README.md) works through a plan for a service whose forecast peak is 1,000 requests per second at 20 ms of worker time each, with a p99 queueing target of 5 ms and an 80 % utilization ceiling:

| Step | Result |
| --- | --- |
| Little's law: average busy workers | 1,000 × 0.02 = 20 |
| Fewest workers meeting the p99 wait and the ceiling (M/M/c) | 28 (27 would give a p99 wait of 6.5 ms) |
| Same, plus one spare (N+1) | 29 |
| Zone loss instead: 4 workers per instance, 3 zones | 4 instances per zone, 12 in total; 8 instances (32 workers) remain after losing a zone |

```python
working = servers_needed(
    arrival_rate=1000.0, service_rate=50.0, max_wait=0.005, q=0.99, spare=0
)  # 28
per_zone = instances_per_zone(working, workers_per_instance=4, zones=3)  # 4
```

The same example shows why utilization ceilings exist (mean wait of 1, 4, 9, 19, and 99 service times at 50, 80, 90, 95, and 99 % utilization on one server) and fits the Universal Scalability Law to load-test results. With contention 0.05 and coherency 0.001, throughput peaks at about 31 workers, and 64 workers deliver less than 32:

| Workers | 1 | 8 | 16 | 32 | 64 |
| --- | --- | --- | --- | --- | --- |
| Requests per second | 1,000 | 5,690 | 8,040 | 9,034 | 7,822 |

The M/M/c formulas assume random arrivals and exponential service times; real traffic is burstier, so treat their waits as a lower bound and confirm with a load test.

## Anti-patterns

- Planning from daily averages, or from a peak measured over a window long enough to smooth away the bursts.
- Capacity per instance taken from a vendor's maximum or a CPU percentage, not from a load test against the latency objective.
- Planning to run at 95 % utilization at peak, or with no capacity left when a zone or a deployment takes some away.
- Adding instances to a system past its scalability peak; scaling stateless tiers while the database connection limit is the real ceiling.
- Discovering a quota or rate limit during the peak; requesting increases without lead time.
- Autoscaling without a maximum, or with a minimum of one instance.

## Security considerations

Capacity and quotas are also abuse limits: a denial-of-service attack or a runaway client consumes capacity like a traffic peak. Keep per-client quotas and shedding so a single caller cannot force scaling to the maximum, and cap autoscaling so an attack cannot create unbounded cost. Capacity models and load-test data must not contain personal data.

## Performance considerations

Headroom costs money, and too little headroom costs latency and availability. Revisit the utilization ceiling with data: measure latency at the planned utilization in load tests, and compare the cost of extra capacity with the cost of missing the SLO.

## Testing requirements

- Load tests that establish each unit's capacity at its latency objective, repeated after significant changes.
- A scalability test at several sizes for services expected to grow by more than one order of magnitude.
- Scaling tests (autoscaling up under load and down after) and, where possible, a zone-loss rehearsal at representative load.
- Unit tests for any in-house capacity calculations, as in the example.

## AI agent instructions

When proposing instance counts, pool sizes, or autoscaling settings, show the inputs (peak rate, per-request cost, latency objective, ceiling, redundancy rule) and the calculation, and mark assumed values for owner confirmation. Check dependency limits (database connections, quotas, rate limits) for every change that adds instances. Do not change production capacity, quotas, or reservations without the owner's approval.

## Verification checklist

- [ ] Peak per operation, burst ratio, seasonality, and growth forecast recorded from production data.
- [ ] Unit capacity measured by load test at the latency objective, in resource terms.
- [ ] Utilization ceiling stated and justified; plan meets peak below it.
- [ ] Plan survives the loss of an instance, a zone (if zonal), and a deployment's capacity.
- [ ] Non-scaling components and the scalability peak identified.
- [ ] Quotas, rate limits, and connection limits fit the plan at peak.
- [ ] Lead times known and review triggers set.
- [ ] Autoscaling has a leading signal, a minimum, a maximum, and has been tested.
- [ ] Cost per unit of demand recorded; plan reviewed quarterly and before peaks.

## References

- [Google SRE book: Handling Overload](https://sre.google/sre-book/handling-overload/) (capacity in resources; checked 2026-12-07)
- [Gunther, Puglia, and Tomasette: Hadoop superlinear scalability, ACM Queue 13(5), 2015](https://queue.acm.org/detail.cfm?id=2789974) (USL, predicting and removing the peak; checked 2026-12-07)
- [Gunther: A General Theory of Computational Scalability Based on Rational Functions](https://arxiv.org/abs/0808.1431) (the USL derivation)
- [R `usl` package vignette](https://stat.ethz.ch/CRAN/web/packages/usl/vignettes/usl.pdf) (fitting the USL by nonlinear regression; checked 2026-12-07)
- [Little's law](https://en.wikipedia.org/wiki/Little%27s_law) and [Erlang C](https://en.wikipedia.org/wiki/Erlang_%28unit%29#Erlang_C_formula) (queueing formulas used in the example)

## Last reviewed

2026-12-07. Sources checked on that date, except the USL derivation and the Wikipedia articles, which are cited for standard formulas that the example's tests check numerically. Review again yearly or when the platform's scaling model changes.
