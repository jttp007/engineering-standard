# Reliability examples

Executable evidence for the [reliability baseline](../../12-reliability-and-sre/reliability-baseline.md), [SLOs and alerting](../../12-reliability-and-sre/slos-and-alerting.md), and [overload and graceful degradation](../../12-reliability-and-sre/overload-and-degradation.md). The code uses only the Python standard library. The SLO and simulation tests run on synthetic counts; the server tests use real sockets on the loopback interface. Each module isolates one rule the standards require, so the tests can show the rule holding and what breaks without it.

## What it contains

| File | What it does |
| --- | --- |
| `rel/slo.py` | Error budgets and burn rates; the SRE Workbook's multiwindow, multi-burn-rate alert rules for a 30-day SLO (page at 14.4x over 1 hour and 5 minutes or 6x over 6 hours and 30 minutes, ticket at 1x over 3 days and 6 hours); a per-minute request log with O(1) windows; and a latency SLI read from an explicit-bucket histogram with OpenTelemetry's recommended `http.server.request.duration` boundaries, refusing thresholds that are not a bucket boundary. |
| `rel/simulation.py` | A deterministic simulation of a server under steady overload: workers, a queue, a client timeout, and three policies (queue everything, bound the queue, drop work whose client can no longer get an answer in time). It reports offered, served, good (answered before the timeout), rejected, dropped, and wasted work. |
| `rel/overload.py` | Deadlines that count down and reserve time for the reply; an async admission controller that bounds concurrent and queued work and never queues longer than a maximum wait or the caller's deadline; and an async circuit breaker that opens after consecutive failures, allows a single trial after a cool-down, counts only real dependency failures, and ignores late results from calls admitted under an earlier state. |
| `rel/server.py` | A small asyncio HTTP server with `/livez` and `/readyz`, readiness that reflects only the instance itself, and a graceful drain: fail readiness, keep serving for the deregistration delay, close the listener, wait for in-flight requests until the grace period ends, then abort what is left. |

## What the tests check

| Test file | Checks |
| --- | --- |
| `test_slo.py` (31) | Budgets and burn rates; the three Workbook rules spend 2 %, 5 %, and 10 % of a 30-day budget and use short windows of 1/12 of the long one; a full outage pages in the first minute; 10 % errors page at minute 9; half a minute of outage does not page; after a 10-minute outage the page clears 30 minutes after the last error and leaves a ticket that clears 6 hours after it; 0.2 % errors (2x burn) open a ticket after 36 hours and never page; errors at exactly the budget rate and periods without traffic never alert; windows cover exactly the most recent minutes; the latency SLI counts buckets at or below the threshold and refuses thresholds between boundaries, histograms without an overflow bucket, and sub-minute windows. |
| `test_simulation.py` (19) | Below capacity every policy serves everything on time; at twice capacity without shedding every request gets a response but goodput falls below 5 % of capacity and over 98 % of the work is wasted, and more load means less goodput; bounding the queue or dropping expired work keeps goodput at 97 % of capacity or more at 1.1x, 2x, and 4x load with no wasted work; a queue deeper than the timeout allows wastes over 90 % of the work it serves. |
| `test_overload.py` (22) | A deadline counts down, reserves time for the reply, and refuses a downstream call that cannot finish; a full queue rejects at once and queued work runs when slots free; with no queue, work is rejected as soon as every slot is busy; waiters give up after the maximum wait or the caller's deadline, whichever is sooner, and free their queue place; work whose deadline passed is never started; failing work releases its slot; the breaker opens after consecutive failures and stops calling the dependency, resets on success, closes after a successful trial, reopens for a full period after a failed one, allows one trial at a time, frees the trial slot on cancellation, ignores results from before it opened, and does not count errors that are not dependency failures. |
| `test_server.py` (7) | Not ready before start; an instance that cannot serve fails readiness but stays live; draining fails readiness at once while liveness and requests keep working until the deregistration delay ends; afterwards new connections are refused; in-flight requests finish during the drain; a request still running when the grace period ends is aborted and the drain returns on time; the grace period must outlast the deregistration delay; draining a server that never started is an error. |

## Run it

Python 3.12 or newer. The package itself has no dependencies; the lock file pins the test tools.

```bash
cd examples/reliability
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.lock
pytest && ruff format --check . && ruff check . && mypy
```

## Recorded result

On 2026-12-07 in a Linux container: 79 passed on Python 3.14.6 (three consecutive runs) and on Python 3.12.3. Tools: pytest 9.2.0, Ruff 0.17.6, mypy 2.4.1 (strict).

Thirty-eight mutations each failed at least one test: ignoring the short window; ignoring the long window; letting a ticket override a page; a page threshold of 1.44 instead of 14.4; a short window that is not 1/12 of the long one; a window one minute short; accepting sub-minute windows; dividing by zero when there is no traffic; accepting a 100 % SLO; looking up the bucket with `bisect_right`; excluding the threshold's own bucket; accepting thresholds between boundaries; computing the remaining budget from the good count; dropping only work that has already expired instead of work that cannot finish in time; charging a full service time for dropping a request; ignoring the queue bound; an off-by-one queue bound; not capping the wait by the deadline; starting work whose deadline has passed; leaking a slot when work fails; leaking a queue place when a waiter times out; letting the remaining time go negative; reserving no time for the reply; an off-by-one breaker threshold; not resetting the failure count on success; applying stale results; allowing concurrent trials; closing after a failed trial; counting healthy errors as failures; keeping the trial slot after cancellation; not timing the open period; reporting ready while draining; reporting ready when the instance cannot serve; tying liveness to readiness; closing the listener before the deregistration delay; waiting past the grace period; accepting a grace period equal to the delay; and never flagging the drain. One of them (applying stale results) survived the first version of the tests, because a stale success while the breaker is open changes nothing; the test now also delivers a stale result while a trial is running.

## Limits

- The simulation is deterministic: steady arrivals and fixed service times. Real traffic is bursty and service times vary, so queues build and latency rises well before 100 % utilization; the collapse it shows is the best case. Load-test the real service past its limit to find its knee.
- Alert rules here are evaluated in Python over per-minute counts. In production they are recording and alerting rules in the metrics system (for example Prometheus rules generated from an OpenSLO or Sloth definition), and the 3-day window needs that much retained data.
- The server parses only the request line, closes every connection after one response, and has no TLS. It shows the drain sequence; a production server gets the same behavior from its framework and platform settings (load-balancer deregistration delay, Kubernetes `preStop` and `terminationGracePeriodSeconds`).
- The admission controller and breaker are per process. Fleet-wide limits (rate limits, retry budgets, quotas) need shared state or a proxy that enforces them.
