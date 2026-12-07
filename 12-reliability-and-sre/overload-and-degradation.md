---
id: reliability.overload-and-degradation
status: draft
owner: Reliability Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Overload and graceful degradation

## Objective

Keep doing useful work when demand exceeds capacity or a dependency fails: answer what can still be answered in time, refuse the rest quickly and cheaply, degrade deliberately instead of collapsing, and recover without a person restarting things.

## Scope

Covers load shedding and admission control, queue limits, server-side deadlines, client-side throttling, circuit breakers, bulkheads, degraded modes and fallbacks, health endpoints, graceful shutdown, and safe startup. Client timeouts, retries, backoff, and load-balancer settings are in [timeouts, retries, and load balancing](../09-networking/timeouts-retries-and-load-balancing.md); Kubernetes probe and rollout settings are in the [Kubernetes guide](../14-technology-standards/infrastructure/kubernetes.md); sizing is in [capacity planning](../11-performance-and-scaling/capacity-planning.md) and load testing in [measuring performance](../11-performance-and-scaling/measuring-performance.md); recovering lost data is in [backup and disaster recovery](../08-infrastructure/backup-and-disaster-recovery.md).

## Current context (checked 2026-12-07)

- **Goodput is the measure.** The Amazon Builders' Library defines goodput as the part of throughput handled without errors and fast enough to be useful, and shows that once latency passes the clients' timeouts, an overloaded server keeps working at full speed while almost nothing it returns is useful. It recommends rejecting excess work early, bounding how long a request can wait in a queue, throwing away requests that are too old, considering LIFO queues, never shedding the load balancer's health checks, and load testing far past the point where the service breaks.
- **Google's SRE book gives concrete limits.** Retry at most three attempts per request and keep retries under about 10 % of a client's requests; keep queues small relative to the worker pool (50 % or less); give requests a criticality so the least important are shed first; and throttle on the client side once requests reach K times accepted requests over the last two minutes (it prefers K = 2), rejecting locally with probability max(0, (requests − K × accepts) / (requests + 1)). It recommends measuring capacity in resources (usually CPU) rather than in requests per second, and propagating deadlines and cancellation through the whole stack.
- **Kubernetes keeps terminating pods out of rotation, but not instantly.** EndpointSlices mark a terminating pod's endpoint as not ready, with separate `serving` and `terminating` conditions, and since v1.28 (KEP-1669, stable) kube-proxy sends traffic to terminating endpoints only when no other ready endpoints remain. Endpoint removal propagates to proxies, ingress controllers, and cloud load balancers while the pod is already shutting down, so pods must keep serving for a short delay. The `preStop` `sleep` action for that delay is stable since v1.34; `terminationGracePeriodSeconds` defaults to 30 seconds, after which remaining processes are killed.
- **Circuit breakers have converged on one shape.** The Azure Architecture Center describes closed, open, and half-open states, a limited number of trial requests in half-open, one breaker per independent resource (per shard, not per store), and fallbacks such as cached or default data while open.

## Engineering principles

- **Goodput, not throughput.** A response that arrives after the client gave up costs as much as a useful one and is worth nothing.
- **Decide early and cheaply.** Rejecting a request should cost a tiny fraction of serving it, and happen before the expensive part.
- **Bound everything that can grow.** Concurrency, queues, connections, retries, and memory per request all have limits, chosen on purpose.
- **Degrade on purpose.** Decide in advance what the service stops doing first, and never degrade correctness, security, or money handling.
- **Recover without heroics.** After the overload ends or the dependency returns, the service returns to normal by itself.

## Requirements

1. **Concurrency and queue limits.** Every server bounds in-flight work (workers, connections, or a concurrency limit) and the queue in front of it. Size the queue by time, not count: the longest wait must leave enough of the client's deadline to do the work (maximum wait ≤ client timeout − service time). When the queue is full, reject.
2. **Fast, honest rejection.** Shed with 503 Service Unavailable when the server is overloaded and 429 Too Many Requests when one client exceeds its quota, with `Retry-After` where a useful value exists. Reject before expensive work (database calls, large body parsing, downstream requests). Count and expose every rejection.
3. **Deadlines on the server.** Accept the caller's deadline (or a default), skip queued work whose deadline has passed or cannot be met, pass the remaining time minus a reserve for your own reply to downstream calls, and cancel work when the caller disconnects. Do not invent a fresh, longer timeout downstream.
4. **Priorities.** Classify requests by criticality (for example interactive, background, batch) and shed the least critical first. Health checks, control-plane traffic, and requests that complete work already in progress (a payment capture after its authorization) are protected or have reserved capacity.
5. **Client-side protection.** Clients cap retries per request and keep a retry budget, back off with jitter, honor `Retry-After`, and treat 503 from an overloaded service as a signal to slow down. High-volume internal clients use adaptive throttling. Retry at one layer only ([timeouts and retries](../09-networking/timeouts-retries-and-load-balancing.md)).
6. **Circuit breakers per dependency.** Wrap calls to each independently failing dependency (each host, shard, or provider) in a breaker that opens after consecutive or recent failures, stays open for a cool-down, then lets a limited trial through. Count only failures that say the dependency is unhealthy (timeouts, connection errors, 5xx, throttling), not answers such as "not found" or "invalid input". Ignore results of calls admitted before the breaker changed state. Every breaker has a defined fallback and emits its state as a metric.
7. **Bulkheads.** Give each dependency, and each tenant or workload class where one can starve another, its own pool or concurrency limit, so one slow dependency cannot hold every worker.
8. **Planned degraded modes.** List what the service does when each dependency is slow or down (serve cached or stale data with an indication, hide a recommendation panel, queue writes that can wait, switch off expensive features) and what it must never do (skip authorization, accept a payment it cannot record, lose a write it acknowledged). Degraded modes are switchable by configuration or feature flag without a deployment, and are exercised in tests.
9. **Health endpoints with distinct meanings.** Liveness answers "is this process able to make progress?" and never checks dependencies: a restart does not fix a database outage. Readiness answers "should this instance get traffic now?": false while starting, while the instance itself cannot serve (configuration or caches not loaded), and from the moment it starts draining, but not because a shared dependency is down, or one database blip removes every instance at once. Use a startup probe for slow starts. Health endpoints are cheap, never shed, unauthenticated only if they reveal nothing sensitive, and do not return dependency details to the public.
10. **Graceful shutdown.** On a termination signal: fail readiness at once; keep accepting and serving for a deregistration delay long enough for load balancers and proxies to stop sending traffic (a `preStop` sleep or an application delay, typically 5 to 15 seconds, measured on the platform); then stop accepting, let in-flight requests finish, and abort whatever is still running when the grace period ends; close long-lived connections politely (HTTP/2 GOAWAY, WebSocket close frames, consumer group leave) and flush telemetry. The platform's grace period exceeds the deregistration delay plus the longest request deadline.
11. **Safe startup.** Do not report ready until configuration is loaded, connections are open, and caches that the service needs for its normal capacity are warm. Ramp traffic to new instances gradually where the load balancer supports it, and spread reconnects and cache refreshes with jitter so a restart does not cause a stampede.
12. **Overload testing.** Load test each service past its capacity and check that goodput levels off near capacity instead of collapsing, that latency for admitted requests stays within the SLO, that rejections are fast, and that the service recovers after the load drops. Inject dependency failures and slowness and check that breakers open, fallbacks work, and the breaker closes again on recovery.
13. **Signals.** Expose in-flight work, queue length and age, rejected, timed-out-in-queue, and dropped-as-expired counts, breaker state changes, and whether any degraded mode is active. Shedding that lasts longer than a burst opens a ticket for capacity work; widespread shedding affects the SLO and pages through it ([SLOs and alerting](slos-and-alerting.md)).

## Recommended practices

- Prefer adaptive concurrency limits (which lower the limit when latency rises) over fixed request-rate limits for protecting a server; keep fixed quotas for fairness between clients.
- Use LIFO or deadline-aware dequeuing when stale requests are common: the newest request is the one whose client is most likely still waiting.
- Make rejection the cheapest code path: reject in the load balancer, proxy, or the first middleware, before authentication calls to other services where possible.
- Give every degraded mode an owner, a dashboard indicator, and a runbook entry; test it in a game day at least once a year.
- Keep fallbacks simple and local (a cache, a static default); a fallback that calls another remote service can fail the same way.
- Treat autoscaling as a complement to shedding, not a replacement: new capacity takes minutes, overload takes seconds.

## Implementation examples

The tested [reliability example](../examples/reliability/README.md) simulates ten workers at 100 ms each (capacity 100 requests per second) whose clients give up after 1 second, for 60 seconds at twice that capacity:

| Policy | Answered | Answered in time | Goodput |
| --- | --- | --- | --- |
| Queue everything | 12,000 | 180 | 3 per second |
| Queue at most 50, reject the rest | 6,050 | 6,050 | about 100 per second |
| Drop queued work that cannot finish in time | 6,090 | 6,090 | about 100 per second |

The server that queued everything was busy the whole time and almost all of its work was wasted. Its admission controller rejects at once when the queue is full and never queues longer than the maximum wait or the caller's deadline:

```python
async def run(self, work, deadline=None):
    if self._slots.locked():
        if self._waiting >= self._max_queue:
            self.rejected += 1
            raise Rejected("queue full")
        self._waiting += 1
        try:
            wait = self._max_wait
            if deadline is not None:
                wait = min(wait, deadline.remaining())
            await asyncio.wait_for(self._slots.acquire(), timeout=wait)
        except TimeoutError:
            self.timed_out += 1
            raise Rejected("waited too long for a slot") from None
        finally:
            self._waiting -= 1
    else:
        await self._slots.acquire()
    try:
        if deadline is not None:
            deadline.check()  # the caller has given up: do not start
        return await work()
    finally:
        self._slots.release()
```

Its server drains in the order Requirement 10 describes, and the tests use real sockets to show readiness failing at once, requests still served during the deregistration delay, new connections refused afterwards, in-flight requests finishing, and a stuck request aborted when the grace period ends. On Kubernetes the same sequence is configured like this (values are illustrative; measure the deregistration time on your platform):

```yaml
spec:
  terminationGracePeriodSeconds: 45   # > preStop sleep + longest request deadline + shutdown work
  containers:
    - name: api
      lifecycle:
        preStop:
          sleep:
            seconds: 10               # keep serving while endpoints are removed everywhere
      readinessProbe:
        httpGet: { path: /readyz, port: http }
        periodSeconds: 5
      livenessProbe:
        httpGet: { path: /livez, port: http }
        periodSeconds: 10
        failureThreshold: 3
```

## Anti-patterns

- Unbounded queues, or queues sized in requests without regard to how long the last request waits.
- Letting overload show up as timeouts instead of fast rejections; retrying 503s immediately; retrying at every layer.
- Doing expensive work (database reads, downstream calls) before deciding to reject.
- Liveness probes that check the database or other dependencies; readiness that fails on a shared dependency outage and empties the whole pool.
- Exiting immediately on SIGTERM, or stopping the listener before load balancers have stopped sending traffic.
- One circuit breaker for a whole sharded store; breakers that count 4xx answers as failures; breakers without a fallback or without metrics.
- A "degraded mode" that has never been switched on outside an incident.
- Autoscaling as the only overload protection.

## Security considerations

Load shedding and rate limits are also denial-of-service defenses: per-client quotas stop one caller from consuming shared capacity, and cheap rejection limits the cost of abusive traffic. Degraded modes must not weaken authentication, authorization, input validation, or audit logging; a fallback that serves cached data must respect the same access rules as the live path. Health endpoints must not expose versions, dependency names, or connection strings to unauthenticated callers.

## Performance considerations

Admission control and breakers add a few microseconds per call; measure them on the hot path but do not remove them for speed. Queue limits trade a higher rejection rate for lower latency for admitted requests; tune them with load tests against the SLO, not by intuition. Capacity models based on CPU or other resources hold up better than request-per-second limits when request cost changes.

## Testing requirements

- Unit tests for admission control (full queue, maximum wait, deadline, slot release on failure), deadline arithmetic, and breaker transitions, including stale results and cancelled trials, as in the example.
- An integration test of graceful shutdown with real connections: readiness fails, in-flight requests finish, new connections are refused after the delay, and stuck requests are aborted within the grace period.
- Load tests past capacity that record goodput, rejection latency, and recovery time; fault-injection tests for slow and failing dependencies.
- A test or game day for each degraded mode.

## AI agent instructions

When adding a dependency call, state its timeout, deadline source, retry policy, breaker, and fallback. When adding a queue, pool, or cache, state its bound and what happens when it is full. Do not add dependency checks to liveness probes, or shared-dependency checks to readiness. Do not remove limits, raise timeouts, or disable shedding to make a load test pass; report the capacity it found instead. Do not change production limits or switch degraded modes on live systems without the owner's approval.

## Verification checklist

- [ ] In-flight work and queues are bounded; queue wait is bounded by time and leaves room for the work.
- [ ] Overload is rejected early with 503 or 429 (and `Retry-After` where useful) and counted.
- [ ] Deadlines are accepted, checked before starting work, propagated with a reserve, and cancellation is honored.
- [ ] Requests have priorities; health checks and critical work are never shed.
- [ ] Clients cap retries, keep a retry budget, back off with jitter, and retry at one layer.
- [ ] Each independent dependency has a breaker counting only real failures, with a fallback and metrics.
- [ ] Degraded modes are listed, switchable without a deployment, tested, and never weaken correctness or security.
- [ ] Liveness checks only the process; readiness checks only the instance and fails during draining.
- [ ] Shutdown fails readiness, waits out deregistration, drains within a grace period that exceeds delay plus longest deadline.
- [ ] Load tests past capacity show goodput holding and the service recovering.

## References

- [Amazon Builders' Library: Using load shedding to avoid overload](https://aws.amazon.com/builders-library/using-load-shedding-to-avoid-overload/) (David Yanacek; checked 2026-12-07)
- [Google SRE book: Handling Overload](https://sre.google/sre-book/handling-overload/) and [Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/) (checked 2026-12-07)
- [KEP-1669: Proxy terminating endpoints](https://www.kubernetes.dev/resources/keps/1669/) (stable in v1.28) and [KEP-3960: Pod lifecycle sleep action](https://www.kubernetes.dev/resources/keps/3960/) (stable in v1.34) (checked 2026-12-07)
- [Kubernetes: termination of pods](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/) and [Google Cloud: Kubernetes best practices, terminating with grace](https://cloud.google.com/blog/products/containers-kubernetes/kubernetes-best-practices-terminating-with-grace) (30-second default grace period, SIGKILL after it)
- [Azure Architecture Center: Circuit Breaker pattern](https://learn.microsoft.com/azure/architecture/patterns/circuit-breaker) (checked 2026-12-07)
- [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html) (503 and `Retry-After`) and [RFC 6585](https://www.rfc-editor.org/rfc/rfc6585.html) (429 Too Many Requests)

## Last reviewed

2026-12-07. Sources checked on that date, except the Kubernetes termination page, whose text could not be extracted by the fetch tool; its 30-second default and SIGKILL behavior were taken from the Google Cloud article and the KEPs above. Review again when Kubernetes changes pod termination or endpoint behavior, and after any incident involving overload, a dependency outage, or a failed rollout.
