---
id: data.caching-and-redis
status: draft
owner: Data Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Caching and Redis

## Objective

Use caches to reduce latency and load without serving wrong, stale-beyond-budget, or cross-tenant data, and without making the cache a hidden single point of failure.

## Scope

Covers application-level caching patterns, invalidation, stampede protection, and Redis as a cache, rate limiter, lock service, and queue. HTTP and CDN caching are in [performance baseline](../11-performance-and-scaling/performance-baseline.md). Redis engine specifics are in [the Redis guide](../14-technology-standards/databases/redis.md).

## Engineering principles

- **Add a cache only for a measured problem** (a hot read, an expensive computation, a slow dependency) after fixing the query itself.
- **The cache is never the source of truth** for data you cannot rebuild, unless its persistence and recovery have been designed and tested as a database.
- **Every cached value has an owner, a key scheme, a TTL, and an invalidation rule.**

## Requirements

### Patterns

| Pattern | How it works | Use when |
| --- | --- | --- |
| Cache-aside (lazy loading) | Read cache; on miss, read the database and populate the cache with a TTL. Writes go to the database and delete the cache key. | Default for read-heavy data. |
| Read-through or write-through | A library or proxy loads and writes the cache on the application's behalf. | The library's behavior is understood and tested. |
| Write-behind | Writes go to the cache and are flushed to the database later. | Rarely; it risks losing acknowledged writes. Requires a durable queue and an ADR. |
| Precomputed or materialized | A job builds the value ahead of time. | Expensive aggregates with a known refresh schedule. |

### Keys, TTLs, and invalidation

- Keys MUST include every input that changes the value: tenant, user or role if authorization affects the result, locale, and a schema version prefix (`v2:tenant:{t}:product:{id}`). Missing the tenant in a key leaks data across tenants.
- Every key MUST have a TTL unless it is explicitly durable data. Add random jitter to TTLs so many keys do not expire together.
- On write, update the database first, then delete (not overwrite) the cache key. If deletion can fail, the TTL bounds staleness. For stricter freshness, publish invalidation events after commit (outbox) and accept that delivery may be delayed.
- Define the maximum acceptable staleness per cached item. Do not cache data whose staleness causes a security or financial error (permission changes, balances) unless invalidation is synchronous and tested.

### Failure behavior

- The application MUST keep working, possibly slower, when the cache is unavailable: short connect and command timeouts, fall back to the source, and record a metric. Protect the source from the resulting load with rate limits or a circuit breaker.
- Prevent stampedes (many requests recomputing one expired hot key): request coalescing (single flight) in the process, a short Redis lock per key for recomputation, or early probabilistic refresh before expiry.
- Cache negative results ("not found") briefly to absorb repeated lookups of missing keys, with a shorter TTL.

### Redis beyond caching

- **Rate limiting**: increment and set expiry atomically (`MULTI`/`EXEC` or a script). See the example below.
- **Locks**: `SET key token NX PX ttl`, release only if the stored token matches (compare-and-delete script). A lease can expire while a stalled holder keeps working, so protect the actual resource with a fencing token or a conditional write in the database. Do not use a Redis lock as the only protection for money or inventory.
- **Queues and streams**: use Redis Streams with consumer groups and explicit acknowledgment for at-least-once processing, and size persistence for the data loss you can accept. Prefer a durable broker for business-critical workflows. See [background processing](../04-backend/background-processing.md).
- **Eviction**: choose `maxmemory-policy` per instance purpose. Caches use an eviction policy such as `allkeys-lru`; instances holding data that must not disappear (queues, rate-limit state you rely on) use `noeviction` and alert on memory. Do not mix both purposes on one instance.

## Recommended practices

- Track hit ratio, latency, evictions, memory, and connection counts; a falling hit ratio often signals a key-design bug.
- Keep values small and bounded; split large objects.
- Avoid `KEYS`, unbounded `SMEMBERS`/`HGETALL` on large collections, and long-running scripts on shared instances; use `SCAN` and bounded structures.

## Implementation examples

Cache-aside with a tenant-scoped, versioned key, TTL jitter, and graceful degradation (Python, redis-py; from `tests/test_redis.py`):

```python
def get_product_name(r, store, product_id: str, *, tenant: str) -> str | None:
    key = f"v1:tenant:{tenant}:product:{product_id}:name"
    try:
        cached = r.get(key)
        if cached is not None:
            return cached
    except redis.RedisError:
        pass  # degrade to the source of truth; record a metric in real code
    value = store.load(product_id)
    if value is not None:
        try:
            r.set(key, value, ex=300 + random.randrange(30))  # TTL plus jitter
        except redis.RedisError:
            pass
    return value
```

Atomic fixed-window rate limit:

```python
pipe = r.pipeline(transaction=True)      # MULTI/EXEC
pipe.incr(f"rl:{client_id}:{window}")
pipe.expire(f"rl:{client_id}:{window}", window_seconds * 2)
count, _ = pipe.execute()
allowed = count <= limit
```

The suite also verifies owner-checked lock release, that `noeviction` rejects writes at the memory limit while `allkeys-lru` silently evicts, and that an ACL user is confined to its key prefix and command set.

## Anti-patterns

- Cache keys without tenant or authorization context.
- Keys without TTLs, or all keys with the same TTL.
- Updating the cache before the database commit.
- Using a cache instance with an eviction policy to store queues, sessions, or rate limits you depend on.
- `DEL` of a lock without checking the owner token.
- Caching to hide a missing index.

## Security considerations

- Cached data has the same classification as its source. Do not cache secrets or tokens unless required, and then encrypt or hash them and set short TTLs.
- Redis MUST NOT be reachable from untrusted networks. Require authentication with ACL users per application, TLS where the network is not trusted, and disable or restrict dangerous commands (`FLUSHALL`, `CONFIG`, `KEYS`, `DEBUG`) for application users.
- Session stores in Redis need persistence and replication settings that match the session security requirements; see [authentication](../06-security/authentication.md).

## Performance considerations

Measure before and after: a cache that adds a network round trip to every request and has a low hit ratio makes things slower. Keep the cache in the same zone as its clients, and pool connections.

## Testing requirements

- Test cache miss, hit, expiry, invalidation after write, cache outage, and eviction.
- Test that cache keys differ across tenants and roles where the value differs.
- Test stampede protection under concurrent load for hot keys.

## AI agent instructions

Do not add a cache without stating the measured problem, key scheme, TTL, invalidation rule, staleness budget, and outage behavior. Include tenant and authorization context in keys. Do not store critical state in an evicting cache.

## Verification checklist

- [ ] Measured reason for the cache is recorded.
- [ ] Keys include all value-affecting context; every key has a TTL with jitter.
- [ ] Database-first writes and cache deletion are implemented; staleness budget is stated.
- [ ] The service works with the cache down, and stampede protection exists for hot keys.
- [ ] Redis access uses ACL users, private networking, and an eviction policy matching its purpose.

## References

- Redis documentation, [Client-side caching](https://redis.io/docs/latest/develop/clients/client-side-caching/), [Key eviction](https://redis.io/docs/latest/develop/reference/eviction/), [ACL](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/), and [Distributed locks with Redis](https://redis.io/docs/latest/develop/clients/patterns/distributed-locks/) (read with the fencing caveat above); checked 2026-12-07 against Redis 8.12.
- Martin Kleppmann, [How to do distributed locking](https://martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html), 2016 (fencing tokens).
- [OWASP API Security Top 10:2023, API4 Unrestricted Resource Consumption](https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/).
- Executable evidence: [database engine examples](../examples/database-engines/README.md).

## Last reviewed

2026-12-07
