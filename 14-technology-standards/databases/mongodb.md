---
id: technology.database.mongodb
status: draft
owner: Data Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# MongoDB

## Version context

Pin server, driver, and feature compatibility version. Managed services may restrict features and upgrade timing; verify the actual service contract.

## Architecture and structure

Model around access patterns and bounded document ownership. Embed data read and updated together when document size and duplication remain bounded; reference independently owned or unbounded relationships. Set schema validation for critical fields.

## Conventions and dependencies

Use official drivers and explicit connection pooling. Pin driver/server compatibility and review plugins. Use transactions only when cross-document invariants require them and account for their operational cost.

## Security and testing

Enforce authentication, role scope, TLS, network access, field-level data policy, and encrypted backups. Validate filters and updates to prevent operator injection; do not pass user objects directly as query documents. Test shard/replica behavior and transaction failure.

## Performance and deployment

Index actual filters, sort, and shard-key access; review explain plans and index footprint. Bound document size and arrays. Monitor replication lag, working set, connection pool, and slow operations. Plan shard keys for cardinality and distribution only when scale justifies sharding.

## Anti-patterns and production readiness

Avoid unbounded embedded arrays, every relationship as a reference, arbitrary user-supplied operators, and sharding without workload evidence. Verify schema evolution, backup/restore, failover, query plans, and access controls.

## References

- MongoDB data modeling: https://www.mongodb.com/docs/manual/data-modeling/
- MongoDB security checklist: https://www.mongodb.com/docs/manual/administration/security-checklist/

## Last reviewed

2026-12-05
