---
id: technology.database.mongodb
status: draft
owner: Data Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# MongoDB

## Version context

- Current major on 2026-12-07: **MongoDB 9.0** (GA 2026-09-28; latest patch 9.0.8; end of life 2031-10-31). Other supported majors: 8.0 (end of life 2029-10-31) and 7.0 (end of life 2027-08-31). Intermediate releases such as 8.2 and 8.3 have shorter or different support terms; check the [MongoDB software lifecycle schedule](https://www.mongodb.com/legal/support-policy/lifecycles) for the version you run.
- 9.0 behavior changes relevant to this guide: all ingested BSON is validated by default; the server caps concurrently open multi-document transactions (default 10,000; excess fails with `TooManyOpenTransactions`); each query has a default memory limit; a new `constraint` schema validation level guarantees every document satisfies the validator.
- Pin server version, driver version, and feature compatibility version (FCV). Atlas and other managed services control upgrade timing.
- Examples on this page were run against MongoDB 9.0.8 (Docker image `mongo:9.0`, single-node replica set with authentication) with PyMongo 4.20.2.

## Recommended architecture

- Model documents around aggregates that are read and written together, with bounded size. Embed owned, bounded children; reference independent or unbounded ones. See [data modeling](../../05-databases/data-modeling-and-integrity.md).
- Always deploy as a replica set (at least three data-bearing or two data-bearing plus an arbiter only where justified). Transactions and change streams require it.
- Use write concern `majority` (the default for most configurations since 5.0) for data that must survive failover; use read concern `majority` or causal consistency where reads must not see rolled-back data.
- Shard only with measured need and a well-chosen shard key; see [replication and sharding](../../05-databases/replication-partitioning-and-sharding.md).

## Project structure

Keep collection creation, validators, indexes, and roles in versioned migration scripts (for example with a migration library or idempotent startup scripts reviewed like migrations). Do not let indexes be created ad hoc in production.

## Coding conventions

- Define a `$jsonSchema` validator for every collection with required fields, types, numeric ranges, string patterns, and `maxItems` on arrays.
- Use typed models in the application (Pydantic, TypeScript types, POJOs) and validate input types before building queries.
- Prefer single-document atomic updates (`$inc`, `$set` with a filter that encodes the precondition) over multi-document transactions. Use `with_transaction` (or the driver's callback API) when a transaction is needed; it retries transient errors and unknown commit results.
- Always bound queries with filters on indexed fields, projections, and `limit`; set `maxTimeMS` on request paths.

## Dependency management

Use the official driver for your language, pinned and compatible with the server version per the driver compatibility table. Review ODMs for how they build queries and handle validation.

## Security requirements

- Enable authentication and authorization (SCRAM-SHA-256, X.509, or platform IAM). Bind to private interfaces only; never expose MongoDB to the internet.
- Require TLS for all connections outside localhost.
- Create application users with least privilege. The built-in `readWrite` role can drop collections in its database; when the application must not, create a custom role with only `find`, `insert`, `update`, and `remove`.
- Prevent operator injection: never pass request objects into filters or updates. Validate that fields expected to be scalars are scalars (a JSON body `{"username": {"$ne": ""}}` otherwise matches any user). Avoid `$where`, `$function`, and `$accumulator` with user input.
- Consider Queryable Encryption or client-side field-level encryption for highly sensitive fields; note that `mongocryptd` is deprecated in 9.0 in favor of the shared library.

## Testing strategy

Run integration tests against a replica set of the production major in a container. Test validators, operator-injection attempts, unique indexes, transaction rollback, roles, and a dump-restore round trip.

## Performance considerations

- Create indexes for filter, sort, and range fields in the order equality, sort, range (the ESR guideline). Verify with `explain("executionStats")` that the winning plan is `IXSCAN` and documents examined are close to documents returned.
- Bound document and array sizes; large documents slow every read and write.
- Monitor slow operations, cache (working set) pressure, replication lag, connection pool usage, and the 9.0 per-query memory limit errors.

## Deployment standards

- Build indexes through migrations; on large collections, schedule builds and watch replication lag.
- Back up with managed continuous backup or filesystem snapshots for large deployments; use `mongodump --archive` for small databases and portability. Test restores. See [backup and recovery](../../05-databases/backup-recovery-and-retention.md).
- Upgrade one major at a time, then raise FCV after validating the application.

## Common anti-patterns

- Passing parsed JSON request bodies straight into `find()` or `update_one()`.
- Unbounded embedded arrays (comments, events) inside a parent document.
- Collections without validators; indexes created by hand in production.
- Running a standalone `mongod` in production (no transactions, no failover).
- Using `readWrite` for an application that must never drop data.

## Production readiness checklist

- [ ] Supported server major, pinned driver, FCV set deliberately.
- [ ] Replica set with tested failover; write concern `majority` for important writes.
- [ ] Authentication, TLS, private networking, least-privilege custom roles.
- [ ] Validators on all collections; input type checks prevent operator injection.
- [ ] Indexes defined in migrations and verified with `explain`.
- [ ] Backup and restore tested; monitoring for slow queries, lag, and memory limits.

## Implementation examples

Rejecting operator injection (from `tests/test_mongodb.py`):

```python
def find_user(db, username: object):
    if not isinstance(username, str) or not 1 <= len(username) <= 64:
        raise ValueError("username must be a non-empty string")
    return db.users.find_one({"username": username})
```

A validator with bounded arrays:

```python
db.create_collection("invoices", validator={"$jsonSchema": {
    "bsonType": "object",
    "required": ["tenant_id", "amount_minor", "currency"],
    "properties": {
        "tenant_id": {"bsonType": "string"},
        "amount_minor": {"bsonType": "long", "minimum": 0},
        "currency": {"bsonType": "string", "pattern": "^[A-Z]{3}$"},
        "lines": {"bsonType": "array", "maxItems": 500},
    },
}}, validationAction="error")
```

The [examples suite](../../examples/database-engines/README.md) also verifies `COLLSCAN` to `IXSCAN` after indexing, transaction rollback and `with_transaction`, role confinement (including that `readWrite` can drop collections), and a `mongodump`/`mongorestore` round trip.

## References

- [MongoDB 9.0 release notes](https://www.mongodb.com/docs/manual/release-notes/9.0/); checked 2026-12-07.
- MongoDB manual: [Schema validation](https://www.mongodb.com/docs/manual/core/schema-validation/), [Transactions](https://www.mongodb.com/docs/manual/core/transactions/), [Security checklist](https://www.mongodb.com/docs/manual/administration/security-checklist/), [Built-in roles](https://www.mongodb.com/docs/manual/reference/built-in-roles/), [Indexing strategies](https://www.mongodb.com/docs/manual/applications/indexes/); checked 2026-12-07.
- [OWASP Web Security Testing Guide v4.2: Testing for NoSQL injection](https://github.com/OWASP/wstg/blob/v4.2/document/4-Web_Application_Security_Testing/07-Input_Validation_Testing/05.6-Testing_for_NoSQL_Injection.md).

## Last reviewed

2026-12-07
