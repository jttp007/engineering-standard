---
id: networking.timeouts-retries-and-load-balancing
status: draft
owner: Network Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Timeouts, retries, and load balancing

## Objective

Keep a slow or failing dependency from taking down its callers: bound every network wait, retry only when it is safe and useful, and spread load so that one bad instance or one outage does not cascade.

## Scope

Covers connect, read, idle, and overall timeouts; deadlines passed between services; retries, backoff, jitter, and retry budgets; idempotency at the network layer; and load-balancer health checks, draining, and idle-timeout alignment. Idempotency keys inside an API are designed in [API design](../04-backend/api-design.md); queue redelivery is in [background processing](../04-backend/background-processing.md); capacity is in [performance](../11-performance-and-scaling/performance-baseline.md); server-side overload protection, circuit breakers, health endpoints, and the shutdown sequence are in [overload and graceful degradation](../12-reliability-and-sre/overload-and-degradation.md).

## Engineering principles

- **No wait is unbounded.** A call without a timeout lasts as long as the other side decides. The example's socket without a timeout was still waiting after a second and would have waited until the server closed the connection.
- **A timeout is not a deadline.** Most client timeouts bound one socket operation. A server that sends a byte just before each timeout never trips it: in the example, a 0.5-second timeout let a response trickle in for 2 seconds. Only an overall deadline, checked between reads, bounds the whole call.
- **Retries multiply load.** Three attempts at each of three layers send 27 requests to the bottom layer for one user request, exactly when it is already failing. Retry at one layer, with a budget.
- **Only safe requests repeat.** After a timeout or reset you do not know whether the server acted. Repeat only idempotent requests, or requests with an idempotency key the server deduplicates.

## Timeouts and deadlines

1. Set an explicit connect timeout (short, typically well under a second inside a region) and a read or response timeout on every client, including database drivers, HTTP clients, gRPC stubs, and SDKs. Library defaults are often unlimited or very long.
2. Give each incoming request a deadline, derive the deadline of every downstream call from the time that remains, and stop work when it passes. gRPC propagates deadlines natively; over HTTP, pass the remaining budget explicitly (for example a header with an absolute time or a duration) and subtract the time already spent.
3. Choose values from measured latency: start from the dependency's p99 or p99.9 under normal load plus a margin, not from a round number. A caller's deadline must be longer than the sum of what it waits for, or its downstream timeouts are meaningless.
4. Align timeouts along the path so that the layer closest to the client gives up last: client deadline > edge proxy > service > dependency. Otherwise a proxy returns 504 while the service is still working, or the client abandons requests that keep consuming capacity.
5. Align idle timeouts the other way round for kept-alive connections: the server behind a load balancer must keep idle connections open longer than the load balancer does. AWS Application Load Balancers default to a 60-second idle timeout and ask targets to use a longer one; Node.js 22 closes idle connections after 5 seconds by default (`server.keepAliveTimeout`), so the balancer can send a request on a connection the server is closing and return 502.

## Retries

1. Retry only transient failures: connection refused, connection reset, timeouts, and HTTP 429, 502, 503, and 504. Do not retry 400, 401, 403, 404, 409, 422, or a generic 500 unless the API documents that it is transient.
2. Retry only when repeating is safe. GET, HEAD, OPTIONS, PUT, and DELETE are idempotent by definition (RFC 9110 section 9.2.2), although an implementation can still break that. POST and PATCH repeat only with an idempotency key that the server stores and deduplicates. A refused connection never reached the server, so any request can be retried after it.
3. Limit attempts per request (three in total is a common default: the AWS SDKs default to three, and Google's SRE guidance uses up to three).
4. Wait between attempts with exponential backoff and full jitter: a random delay between zero and `min(cap, base × 2^attempt)`. Without jitter, clients that failed together retry together. Honour `Retry-After` when the server sends it.
5. Never wait past the caller's deadline. If the next wait would overrun it, return the last error now.
6. Cap retries with a retry budget: allow retries only while they stay under a fixed share of requests (for example 10%), shared across all requests from a client process. Per-request limits alone still triple the load during a full outage; a budget keeps it near 1.1 times. The AWS SDKs implement a similar token bucket in their standard retry mode, which became the default in most of them on 2026-11-10 (Kotlin was still pending).
7. Retry at one layer only, normally the one directly above the failing dependency or the edge, and make the others fail fast.

## Load balancing

- Use active health checks that test the instance's own ability to serve (a readiness endpoint), not its dependencies; a dependency outage should not remove every instance at once. Combine them with passive outlier detection where the proxy supports it.
- Drain connections on shutdown: stop accepting new requests, let in-flight requests finish within a bound, then exit. Match the drain time to the platform (load-balancer deregistration delay, Kubernetes `terminationGracePeriodSeconds` and readiness).
- Prefer least-outstanding-requests or a power-of-two-choices algorithm over plain round robin when request costs vary.
- Bound queues and connection pools; reject excess work quickly (429 or 503 with `Retry-After`) instead of letting queues grow until everything times out.
- Spread instances across failure domains, and keep enough capacity for one domain to fail.

## Implementation examples

A request with a connect timeout, a per-read timeout, and a deadline that is checked before every read, from the tested [networking example](../examples/networking/README.md):

```python
connection = http.client.HTTPConnection(host, port, timeout=min(connect_timeout, deadline.check()))
connection.connect()
sock = connection.sock
sock.settimeout(min(read_timeout, deadline.check()))
connection.request(method, path, body=body, headers=headers)
response = connection.getresponse()
while not response.isclosed():
    sock.settimeout(min(read_timeout, deadline.check()))  # raises DeadlineExceeded when time is up
    chunk = response.read1(65536)
    if not chunk:
        break
    chunks.append(chunk)
```

Backoff with full jitter and a retry budget:

```python
def delay(self, retry: int, rng: random.Random) -> float:
    return rng.uniform(0, min(self.cap, self.base * 2**retry))


class RetryBudget:
    """Each request earns `ratio` tokens; each retry spends one."""

    def record_request(self) -> None:
        self.tokens = min(self.capacity, self.tokens + self.ratio)

    def try_spend(self) -> bool:
        if self.tokens >= 1:
            self.tokens -= 1
            return True
        return False
```

What the tests measured: 1,000 requests to a backend that always returned 503 caused 3,000 attempts with three attempts each and no budget, and 1,109 with a 10% budget (the test allows up to 1,110); three layers of three attempts sent 27 requests to the backend, and retrying at one layer sent 3.

## Anti-patterns

- Default or infinite timeouts on HTTP clients, database drivers, and SDK calls.
- Relying on a per-read socket timeout as if it limited the whole request.
- Retrying everything, including POST without an idempotency key, 4xx responses, and requests whose deadline has passed.
- Immediate retries or fixed delays without jitter; retry loops without an attempt limit.
- Retries at every layer of the stack.
- Health checks that call the database, so a database blip fails every instance's check at once.
- A backend keep-alive timeout shorter than the load balancer's idle timeout.

## Security considerations

Timeouts on servers are also a denial-of-service control: bound header and body read times so slow clients cannot hold connections (the [Nginx guide](../14-technology-standards/infrastructure/nginx.md) covers proxy limits). Rate limits and retry budgets protect shared dependencies from both attacks and your own clients. Idempotency keys must be scoped to the caller so one tenant cannot replay or observe another's results.

## Performance considerations

Timeouts that are too long hold threads, connections, and memory during incidents; timeouts that are too short cause retries and false failures during normal load peaks. Hedged requests (sending a second request after the p95 latency) can cut tail latency for idempotent reads, but they add load and need a budget like retries.

## Testing requirements

- Test against misbehaving servers, not only against servers that are down: one that accepts and never responds, one that responds slowly byte by byte, one that returns 503 with and without `Retry-After`, and one that refuses connections. The example implements each in a few lines.
- Assert both the outcome and the elapsed time, and count the requests the server received.
- Run fault-injection or chaos exercises in a test environment for the real dependency chain, and check that the alerts fire.

## AI agent instructions

When adding or changing a network call, state its connect timeout, read timeout, deadline source, retry policy, and idempotency. Do not add retries to non-idempotent operations without an idempotency key. Do not raise a timeout to make a flaky test pass without finding why the call is slow.

## Verification checklist

- [ ] Every client call has explicit connect and read timeouts and inherits a deadline.
- [ ] Timeouts decrease along the call path; backend idle timeouts exceed the load balancer's.
- [ ] Retries only for transient failures and safe requests, with exponential backoff, full jitter, `Retry-After`, an attempt limit, and a shared budget.
- [ ] Retries happen at one layer.
- [ ] Health checks test the instance itself; shutdown drains in-flight requests.
- [ ] Tests cover silent, slow, overloaded, and refusing servers with elapsed-time and request-count assertions.

## References

- [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (idempotent methods, `Retry-After`, 429 is defined in [RFC 6585](https://www.rfc-editor.org/rfc/rfc6585))
- [The Idempotency-Key HTTP Header Field](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/) (Internet-Draft, version 09 of 2026-11-21, not yet an RFC)
- [Google SRE book: Handling Overload](https://sre.google/sre-book/handling-overload/) and [Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/)
- [Amazon Builders' Library: Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter)
- [AWS SDKs: updated default retry behavior](https://aws.amazon.com/blogs/developer/updated-default-retry-behavior-for-aws-sdks-and-tools/) (November 2026) and [retry behavior reference](https://docs.aws.amazon.com/sdkref/latest/guide/feature-retry-behavior.html)
- [Application Load Balancer attributes](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/edit-load-balancer-attributes.html) (idle timeout and keep-alive)
- [gRPC deadlines](https://grpc.io/docs/guides/deadlines/) and [gRPC retry](https://grpc.io/docs/guides/retry/)

## Last reviewed

2026-12-07
