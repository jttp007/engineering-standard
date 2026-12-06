---
id: technology.database.redis
status: draft
owner: Data Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Redis

## Version context

State the Redis server product, major version, hosting model, and client compatibility; managed Redis-compatible products may have different commands and guarantees.

## Architecture and structure

Choose Redis for cache, ephemeral coordination, rate limits, queues, or durable data only when its persistence, eviction, replication, and recovery semantics match the requirement. Define key namespaces, ownership, TTL, size bounds, and schema/version changes.

## Conventions and dependencies

Use maintained clients, pooled connections, parameterized command APIs, and atomic scripts/functions only when their execution limits are understood. Avoid keyspace-wide scans on request paths.

## Security and testing

Use private network access, TLS, ACL users, command restrictions, secret rotation, and protected backups. Treat cache contents as sensitive data. Test outages, eviction, failover, replication, and stale-cache behavior.

## Performance and deployment

Bound memory and client pools; monitor evictions, fragmentation, command latency, blocked clients, persistence, and replication lag. Choose persistence settings intentionally. Use TTL jitter and request coalescing to reduce synchronized expiry and stampedes.

## Anti-patterns and production readiness

Avoid default unsecured exposure, unbounded keys/values, cache as sole source of critical truth without durable guarantees, blocking commands on shared instances, and locks without expiry/fencing. Verify persistence and recovery behavior for the selected service.

## References

- Redis documentation: https://redis.io/docs/latest/
- Redis security: https://redis.io/docs/latest/operate/oss_and_stack/management/security/

## Last reviewed

2026-12-05
