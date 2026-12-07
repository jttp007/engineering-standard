---
id: performance.measuring-performance
status: draft
owner: Performance Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Measuring performance

## Objective

Produce performance numbers that are representative, reproducible, and honest about the slowest requests, so that decisions about optimization, capacity, and releases rest on evidence instead of averages and impressions.

## Scope

Covers latency and throughput metrics, percentiles and histograms, aggregation across instances, load testing (workload models, coordinated omission, test types), micro-benchmarks and their statistical comparison, profiling, resource analysis, performance budgets in CI, and how results are reported. Sizing and headroom are in [capacity planning](capacity-planning.md); SLIs and latency SLOs are in [SLOs and alerting](../12-reliability-and-sre/slos-and-alerting.md); browser metrics (Core Web Vitals) are in [rendering and performance](../03-frontend/rendering-and-performance.md); query plans are in [indexing and query performance](../05-databases/indexing-and-query-performance.md).

## Current context (checked 2026-12-07)

- **Load tools separate open and closed workload models.** Grafana k6 (documentation at v2.4.x) runs the open model only with its `constant-arrival-rate` and `ramping-arrival-rate` executors; every other executor is closed, so slow responses reduce the rate of new requests, a problem its documentation calls coordinated omission.
- **Coordinated omission can hide most of the tail.** The wrk2 documentation shows a server with a 1.4-second pause: measured from the scheduled send time the 99th percentile is 1.27 seconds, measured the usual way it is 6.04 ms, about 200 times lower.
- **Prometheus recommends native histograms.** Its practices page says to prefer native histograms over classic histograms and summaries where possible, that summary quantiles cannot be meaningfully aggregated across instances, and that a classic histogram's quantile error is bounded only by the width of the bucket it falls in (its example estimates a 95th percentile of 443 ms when the true value is close to 320 ms).
- **Continuous profiling is becoming a standard signal.** OpenTelemetry Profiles entered public alpha on 26 March 2026 (Collector v0.148.0 or newer, with an eBPF profiler as a Collector receiver); the project says it should not yet be used for critical production workloads.
- **Benchmark comparison tools use non-parametric statistics.** Go's benchstat compares runs with the Mann-Whitney U test at a default alpha of 0.05, recommends at least 10 and ideally 20 runs, interleaving old and new runs, and not rerunning until a result looks significant.

## Engineering principles

- **Distributions, not averages.** Users experience the tail. An average hides it, and a percentile without the count and window behind it hides how much it means.
- **Measure what the user waits for.** Time starts when the user needed the answer, not when the server got around to reading the request.
- **A load test is an experiment.** Write down the workload, the environment, the hypothesis, and the pass criteria before running it.
- **Find the bottleneck before changing anything.** Profile and measure saturation first; optimize the thing that is actually limiting.

## Requirements

1. **Latency as a distribution.** Record latency in histograms and report the percentiles that matter for the service (typically p50, p90 or p95, p99, and p99.9 for high-volume paths) together with the count, the maximum, and the time window. Never report an average alone, and never set a target on one.
2. **Correct aggregation.** Combine histograms (with the same bucket layout, or exponential and native histograms) across instances and time; never average percentiles across instances, time windows, or tests. Use client-side quantile summaries only for a single instance.
3. **Clocks and start times.** Measure durations with a monotonic clock. Client-side measurements start when the request was due to be sent; server-side metrics start when the request was accepted, and the time queued before that (in load balancers, accept queues, or worker pools) is measured separately or acknowledged as missing.
4. **Explicit workload model.** State whether a test uses an open model (requests arrive at a set rate regardless of responses) or a closed model (a fixed number of users each wait for a response). Use the open model for request-driven services used by many independent clients; use the closed model only where concurrency really is fixed (a worker pool, a batch job). Report the achieved rate against the target and any requests the generator could not send on time.
5. **Representative workload and environment.** Use the production mix of operations, payload sizes, data volume and key distribution (including hot keys), cache state (state whether warm or cold), and arrival pattern, on an environment whose versions, instance types, limits, and dependencies match production or whose differences are written down. Use synthetic or masked data, never copied personal data.
6. **Test types with pass criteria.** Run a short smoke test on every change to the test itself; a load test at the expected peak; a stress test past capacity to find the knee and check that overload is handled ([overload and graceful degradation](../12-reliability-and-sre/overload-and-degradation.md)); a soak test for hours to find leaks and slow degradation; and a spike test where traffic can jump. Pass criteria come from the SLOs (percentile latency, error rate, achieved throughput), not from "it did not crash".
7. **A healthy load generator.** Monitor the generator's own CPU, memory, and network, use enough generator machines that it is never the bottleneck, check response bodies for correctness (not only status codes), and count errors and timeouts as failures, never as fast responses.
8. **Micro-benchmarks with statistics.** Use the language's benchmark harness (for example JMH, BenchmarkDotNet, Go's `testing` package, pyperf, or Criterion) so that warm-up, dead-code elimination, and timer resolution are handled. Run at least 10 runs per side, interleaved, on a quiet machine, and compare with a non-parametric test plus a minimum effect size. Fix the number of runs in advance; rerunning until a result is significant is not allowed.
9. **Profiling before optimizing.** Profile CPU (sampling), allocations and heap, lock contention, and off-CPU or I/O wait with production-like data, and keep the profile with the change it justified. Continuous profiling in production is recommended where its overhead has been measured; treat alpha-status signals as non-critical.
10. **Resource analysis.** For each resource (CPU, memory, disks, network, connection and thread pools, locks, queues) check utilization, saturation, and errors (the USE method); for each service check request rate, errors, and duration (the RED signals). Saturation signals include queue length and age, pool wait time, CPU run-queue length and cgroup throttling, and garbage-collection pauses.
11. **Regression tracking.** Track key benchmarks and load-test results per commit or release with their environment, and fail the build on a statistically significant regression larger than an agreed threshold. Store the raw results, not only a summary.
12. **Complete reports.** Every result states the workload model and mix, target and achieved rate, duration and warm-up, environment and versions, percentiles with counts, error rate, resource saturation, and where the raw data is.

## Recommended practices

- Decide the bucket layout of explicit histograms from the latency targets, or use exponential or native histograms so that no boundary has to be chosen in advance.
- Plot latency against throughput while ramping load: the knee where latency turns upward is the practical capacity, usually well before 100 % CPU.
- Keep one end-to-end load test that runs on every release candidate with a fixed workload, so results are comparable over time.
- Repeat a regression on a second machine or run before acting on it when the effect is close to the threshold.
- When a result surprises you, check the measurement first: generator saturation, clock source, warm-up, caching, and coordinated omission explain many "improvements".

## Implementation examples

The tested [performance example](../examples/performance/README.md) sends 100 requests per second for 100 seconds over one connection to a server that stalls for 1 second. Measuring from the actual send time hides the stall:

| Measured from | Requests over 100 ms | p99 | p99.9 |
| --- | --- | --- | --- |
| Actual send time | 1 | 1 ms | 1 ms |
| Scheduled send time | 101 | 101 ms | 911 ms |

The difference is in one line of the generator:

```python
sent = max(scheduled, connection_free)  # one connection: wait for the previous answer
finished = _finish(sent, service_time, stalls)
origin = sent if measure_from is MeasureFrom.SEND else scheduled
latencies.append(finished - origin)
```

Its histogram merges exactly across instances, which averaging percentiles cannot do. A healthy instance (p99 10 ms) and an unhealthy one (5 % of requests at 2 s) average to a p99 of about 1 s, a latency no request had; the merged histogram reports the true 2 s.

An open-model load test in k6 with SLO-based pass criteria. This sketch is not executed in this repository; adjust the rate, duration, and thresholds to the service's workload and SLOs:

```javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    checkout: {
      executor: 'constant-arrival-rate', // open model: arrivals do not wait for responses
      rate: 200,
      timeUnit: '1s',
      duration: '10m',
      preAllocatedVUs: 100,
      maxVUs: 1000,
    },
  },
  thresholds: {
    http_req_duration: ['p(99)<300'],  // milliseconds
    http_req_failed: ['rate<0.001'],
    dropped_iterations: ['count==0'],  // the generator kept to the schedule
  },
};

export default function () {
  const response = http.get(`${__ENV.BASE_URL}/api/checkout/quote`);
  check(response, { 'quote has a total': (r) => r.status === 200 && r.json('total') !== undefined });
}
```

## Anti-patterns

- Reporting average latency, or averaging percentiles across instances or runs.
- Closed-model load tests of public services, and generators that silently fall behind their schedule.
- Benchmarking on a laptop on battery, without warm-up, with one run per side, or rerunning until the result looks good.
- Load testing against an empty database, a warm cache only, or a production-size cluster with a tenth of its data.
- Counting errors or timeouts as fast responses; checking only status codes.
- Optimizing without a profile; changing architecture to fix a bottleneck nobody measured.
- Percentile targets without a volume: a p99.9 over 500 requests is one request.

## Security considerations

Run load tests only against systems you own or are authorized to test, and tell the owners of shared dependencies and providers before you do; an unannounced load test looks like an attack and may breach provider terms. Use synthetic or masked data. Profiles and heap dumps can contain secrets and personal data: restrict access and retention as for production logs. Keep load-test credentials scoped to test accounts.

## Performance considerations

Instrumentation has a cost: histogram updates and sampling profilers are cheap, but per-request logging and tracing at full sampling can change the result. Measure with and without the instrumentation when results are close to a threshold.

## Testing requirements

- Unit tests for any in-house measurement code (histograms, percentile math, comparisons), including the cases in the example.
- A smoke run of each load-test script in CI so scripts do not rot.
- Load, stress, and soak tests before launches and significant changes, with results stored and compared with the previous run.

## AI agent instructions

Do not claim a performance improvement or regression without measurements: state the workload, environment, number of runs, percentiles, and the statistical comparison used. Do not run load tests against systems you have not been authorized to test, and never against production without the owner's explicit approval. When writing load tests, use an open workload model for request-driven services and add thresholds tied to the SLOs. When proposing an optimization, attach the profile or saturation evidence that identifies the bottleneck.

## Verification checklist

- [ ] Latency recorded as histograms; reports give percentiles with counts, maximum, and window.
- [ ] No averaged percentiles; aggregation merges histograms.
- [ ] Client measurements start at the scheduled time; queueing before the server is measured or acknowledged.
- [ ] Workload model stated; open model for request-driven services; achieved rate reported.
- [ ] Workload and environment representative and documented; no copied personal data.
- [ ] Load, stress, soak, and spike tests as needed, with SLO-based pass criteria.
- [ ] Generator health monitored; responses checked for correctness.
- [ ] Benchmarks use a harness, at least 10 interleaved runs, and a non-parametric comparison with a minimum effect.
- [ ] Optimizations backed by a profile; saturation checked with USE and RED.
- [ ] Regressions tracked per commit or release with raw results stored.

## References

- [Grafana k6: open and closed models](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/open-vs-closed/) and [constant arrival rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/) (v2.4.x; checked 2026-12-07)
- [wrk2 README](https://github.com/giltene/wrk2) (coordinated omission and its correction; checked 2026-12-07)
- [Prometheus: histograms and summaries](https://prometheus.io/docs/practices/histograms/) (checked 2026-12-07)
- [OpenTelemetry Profiles enters public alpha](https://opentelemetry.io/blog/2026/profiles-alpha) (26 March 2026)
- [benchstat](https://pkg.go.dev/golang.org/x/perf/cmd/benchstat) (checked 2026-12-07)
- [Brendan Gregg: the USE method](https://www.brendangregg.com/usemethod.html) (checked 2026-12-07)
- [DDSketch: a fast and fully-mergeable quantile sketch with relative-error guarantees](https://arxiv.org/abs/1908.10693) (Masson, Rim, and Lee, VLDB 2019)

## Last reviewed

2026-12-07. Sources checked on that date, except the DDSketch paper, which is cited for the histogram construction without being re-read. Review again when the load-testing tool or metrics backend changes major version and when OpenTelemetry Profiles reaches beta.
