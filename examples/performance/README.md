# Performance examples

Executable evidence for the [performance baseline](../../11-performance-and-scaling/performance-baseline.md), [measuring performance](../../11-performance-and-scaling/measuring-performance.md), and [capacity planning](../../11-performance-and-scaling/capacity-planning.md). The code uses only the Python standard library and is deterministic: synthetic data comes from seeded generators, so the tests show the rules holding without depending on the speed of the machine. Each module isolates one rule the standards require, so the tests can show the rule holding and what breaks without it.

## What it contains

| File | What it does |
| --- | --- |
| `perf/histogram.py` | A latency histogram with logarithmic buckets and a guaranteed relative error (the DDSketch construction): quantiles within the chosen accuracy of the exact value, exact merging of histograms from different instances, zeros counted exactly, and estimates kept within the observed minimum and maximum. |
| `perf/loadgen.py` | A deterministic constant-rate load generator over one connection against a server that can stall. It measures latency either from the actual send time (which hides stalls: coordinated omission) or from each request's scheduled time (the correction wrk2 makes), and counts requests sent late. |
| `perf/queueing.py` | Little's law and the M/M/c formulas: utilization, the Erlang C probability of waiting, mean and percentile queueing time, the number of servers needed to meet a percentile wait target under a utilization ceiling with spare capacity, and the instances per zone needed to survive a zone loss. |
| `perf/usl.py` | The Universal Scalability Law, its peak concurrency, and a least-squares fit of contention and coherency from load-test results. |
| `perf/compare.py` | A benchmark comparison with the Mann-Whitney U test (tie and continuity corrections, as in Go's benchstat and SciPy's asymptotic method): a change is reported only when it is both statistically significant and at least a minimum size, and at least ten runs of each side are required. |

## What the tests check

| Test file | Checks |
| --- | --- |
| `test_histogram.py` (12) | p50, p90, p99, and p99.9 of 10,000 long-tailed latencies are within 1 % (and 5 %) of the exact values; merging two histograms gives exactly the histogram of all values, including zeros; averaging the p99 of a healthy and an unhealthy server reports about 1 s when the true combined p99 is 2 s and no request took 1 s; zeros are exact; a single value is reported exactly; negative, infinite, and NaN latencies, zero counts, bad accuracies and quantiles, empty histograms, and merges of different layouts are refused. |
| `test_loadgen.py` (10) | Without stalls both measurements agree and nothing is sent late; with a 1-second stall in 100 seconds at 100 requests per second, measuring from the send time shows a perfect p99.9 and a single slow sample, while measuring from the schedule shows about 100 slow requests, a p99 above 100 ms, and a p99.9 above 900 ms (over 100 times the uncorrected p99); the generator reports that it fell behind; a stall stretches work already in progress. |
| `test_queueing.py` (27) | Little's law; Erlang C equals 4/9 for three servers offered two erlangs and equals utilization for one server; mean wait is 1, 4, 9, 19, and 99 service times at 50, 80, 90, 95, and 99 % utilization; arrivals at or above capacity are refused as unstable; one pool of 20 servers waits less than a third as long as two pools of 10 at the same utilization; percentile waits invert the tail formula and are zero when most requests never queue; the server count meets the wait target with one spare and the utilization ceiling is strict; the worked plan needs 28 servers, or 4 instances of 4 workers in each of three zones to survive a zone loss; more zones need less spare capacity; layouts where no zone survives are refused. |
| `test_usl.py` (10) | The fit recovers known contention and coherency exactly and the peak at about 31 workers; throughput falls past the peak; contention alone levels off at 1/sigma times one worker; linear scaling fits to zero costs; noisy measurements still locate the peak within 20 %; fits without a single-worker baseline, with too few or repeated levels, or with zero throughput are refused. |
| `test_compare.py` (15) | The U statistic equals a brute-force pair count with ties; p-values match a hand calculation and SciPy 1.18.1's asymptotic Mann-Whitney test, including ties; the same code measured twice is no change; 10 % slower is a regression and 10 % faster an improvement; a 1 % change on a quiet machine is significant but below the 2 % that matters; a 13 % difference in medians from very noisy runs is not significant; one outlier neither creates a regression nor reverses an improvement; identical runs and too few runs are handled. |

## Run it

Python 3.12 or newer. The package itself has no dependencies; the lock file pins the test tools.

```bash
cd examples/performance
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.lock
pytest && ruff format --check . && ruff check . && mypy
```

## Recorded result

On 2026-12-07 in a Linux container: 74 passed on Python 3.14.6 (three consecutive runs) and on Python 3.12.3. Tools: pytest 9.2.0, Ruff 0.17.6, mypy 2.4.1 (strict). The SciPy reference values were computed once with SciPy 1.18.1 in a separate environment and are stored in the test; SciPy is not a dependency.

Thirty-eight mutations each failed at least one test: reporting a bucket's upper bound; rounding the bucket index down; an off-by-one rank; an off-by-one cumulative count; losing zeros on merge; reporting estimates outside the observed range; accepting infinite latencies; losing the maximum on merge; ignoring zeros in quantiles; always measuring from the send time; not stretching work in progress during a stall; unlimited connections; counting every send as late; not delaying arrivals during a stall; a wrong Erlang B recursion; using Erlang B as Erlang C; a mean wait that ignores load; a wait quantile that ignores the chance of waiting; negative wait quantiles; a non-strict utilization ceiling; no spare server; treating full utilization as stable; inverting Little's law; not planning for the zone loss; rounding instances per zone down; a peak that ignores contention; a wrong linearization; no single-worker baseline; linear instead of quadratic coherency; accepting repeated levels; not averaging tied ranks; no continuity correction; no tie correction; reporting tiny changes; ignoring significance; swapping the direction; allowing five runs; and comparing means instead of medians. Three of them (losing zeros on merge, ignoring significance, and comparing means) survived the first version of the tests, which were then strengthened.

## Limits

- The load generator and server are simulated, so the coordinated-omission effect is shown exactly but no real network, kernel, or runtime is measured. Real load tests use a tool with an open workload model (for example k6's arrival-rate executors) and report whether the target rate was achieved.
- M/M/c assumes Poisson arrivals and exponential service times. Real traffic is burstier and service times have heavier tails, so real queues are usually worse; treat the formulas as a lower bound on waiting and confirm with load tests.
- The USL fit needs measurements from a controlled load test at several concurrency levels; it describes one deployment and workload, not the software in general.
- The comparison uses the normal approximation to the U distribution, which is close for ten or more runs per side but not exact for very small samples.
