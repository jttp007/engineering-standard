---
id: technology.database.redis
status: draft
owner: Data Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Redis

## Version context

- Redis Open Source uses standard and extended releases. Standard releases (for example 8.10, 8.12) get fixes until six months after the next minor release; extended releases (8.2, 7.4, 7.2, and the final minor of a series) get security and critical fixes for five years. On 2026-12-07 the latest is **8.12**; **8.2** is the current extended release (supported to September 2030).
- Choose an extended release for systems that upgrade rarely; otherwise stay on the latest standard release.
- Redis 8 Open Source is offered under a choice of licenses that includes AGPLv3. Redis-compatible products (Valkey, managed ElastiCache/MemoryDB, Azure Managed Redis, and others) differ in commands, modules, persistence, and failover. Name the exact product and version.
- Examples on this page were run against Redis 8.12.1 (Docker image `redis:8.12`) with redis-py 8.2.0.

## Recommended architecture

- Decide each instance's purpose: **cache** (data can be lost and rebuilt), or **data** (queues, rate limits, sessions you depend on). Purpose drives eviction, persistence, and replication. Avoid mixing both on one instance.
- Caches: `maxmemory` set, an eviction policy such as `allkeys-lru` or `allkeys-lfu`, persistence optional.
- Data instances: `maxmemory-policy noeviction`, persistence (AOF with `appendfsync everysec`, which can lose about one second of writes, or `always` for stricter durability at a throughput cost) plus RDB snapshots, replicas, and tested failover (Sentinel, Redis Cluster, or managed).
- Use [caching and Redis](../../05-databases/caching-and-redis.md) for patterns, invalidation, locks, and rate limiting.

## Project structure

Document key namespaces in code: one module builds keys (`v{schema}:{tenant}:{entity}:{id}`), so prefixes, versions, and TTLs are consistent and greppable. Keep Lua scripts or Redis Functions in version-controlled files with tests.

## Coding conventions

- Every key has an owner, a namespace prefix, and a TTL unless it is durable data.
- Use atomic commands, `MULTI`/`EXEC`, or a script for multi-step updates. Keep scripts short; they block the server while running.
- Use `SCAN` instead of `KEYS`; avoid unbounded collection reads (`HGETALL`, `SMEMBERS`, `LRANGE 0 -1`) on large keys.
- Set client connect and command timeouts, and use a connection pool.

## Dependency management

Pin server version and client library. Review modules and Redis Stack features as dependencies with their own licenses and upgrade paths.

## Security requirements

- Never expose Redis to the public internet. Bind to private interfaces and restrict with network policy or security groups. Do not rely on `protected-mode` alone: it only applies when no password is set, and the official Docker image starts with it off (observed on `redis:8.12`).
- Disable the unrestricted `default` user, or give it a strong password and no permissions; create one ACL user per application with only the needed key patterns and commands. Deny `FLUSHALL`, `FLUSHDB`, `CONFIG`, `KEYS`, `DEBUG`, `SHUTDOWN`, and scripting unless needed.
- Use TLS where the network path is not fully trusted, including replication and cluster bus traffic.
- Treat cached values with the same data classification as their source; avoid storing secrets and raw tokens.

## Testing strategy

Test against a real Redis of the production version in a container. Cover cache hit, miss, expiry, invalidation, outage fallback, eviction behavior, ACL denials, lock ownership, and rate-limit atomicity.

## Performance considerations

- Monitor memory, evictions, hit ratio, latency (`LATENCY` and slow log), blocked clients, connected clients, and replication lag.
- Keep values small; split large objects. Watch for hot keys and big keys (`redis-cli --bigkeys`, `--hotkeys`).
- Pipeline independent commands to reduce round trips.

## Deployment standards

- Set `maxmemory` and `maxmemory-policy` explicitly; the defaults (no memory limit, `noeviction`) are rarely what a cache needs.
- For data instances, enable persistence, back up RDB or AOF files off host, and test restore and failover.
- Roll out configuration and version upgrades replica-first, then fail over.

## Common anti-patterns

- An open Redis on a public IP or without authentication.
- Using one evicting instance for both cache entries and queue or session data.
- Keys without TTLs; unbounded lists or sets.
- `KEYS *` or large Lua scripts on a shared production instance.
- Releasing a lock with plain `DEL` without checking the owner token; locks without expiry.

## Production readiness checklist

- [ ] Product and version named; extended or current standard release.
- [ ] Instance purpose stated; eviction and persistence match it.
- [ ] Private networking, ACL users per application, dangerous commands denied, TLS where needed.
- [ ] Timeouts, pooling, and outage fallback in clients.
- [ ] Memory, eviction, latency, and replication monitoring with alerts.
- [ ] For data instances: persistence, off-host backups, and tested failover and restore.

## Implementation examples

A least-privilege ACL user (verified in `tests/test_redis.py`):

```text
ACL SETUSER orders-api on >{generated-secret} ~app:* -@all +get +set +del +expire +ttl
```

Owner-checked lock release:

```lua
-- KEYS[1] = lock key, ARGV[1] = the caller's token
if redis.call('get', KEYS[1]) == ARGV[1] then
    return redis.call('del', KEYS[1])
end
return 0
```

The [examples suite](../../examples/database-engines/README.md) also verifies cache-aside with outage fallback, an atomic rate limiter, and that `noeviction` rejects writes at the memory limit while `allkeys-lru` evicts keys.

## References

- [Redis Open Source version management](https://redis.io/docs/latest/operate/oss_and_stack/install/version-mgmt/); checked 2026-12-07.
- Redis documentation: [Security](https://redis.io/docs/latest/operate/oss_and_stack/management/security/), [ACL](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/), [Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/), [Key eviction](https://redis.io/docs/latest/develop/reference/eviction/); checked 2026-12-07.
- [redis-py documentation](https://redis.readthedocs.io/).

## Last reviewed

2026-12-07
