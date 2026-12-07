---
id: data.data-modeling-and-integrity
status: draft
owner: Data Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Data modeling and integrity

## Objective

Design data models that keep business invariants true no matter which code path, script, or operator writes the data, and that fit the real access patterns.

## Scope

Covers relational and document data modeling, normalization and denormalization, keys, constraints, and the representation of money, time, identity, and deletion. Transactions and isolation are in [transactions and concurrency](transactions-and-concurrency.md). Schema change is in [migrations and schema evolution](migrations-and-schema-evolution.md). Domain boundaries and data ownership across services are in [domain-driven design](../01-architecture/domain-driven-design.md).

## Engineering principles

- **The database is the last line of defense for invariants.** Application validation improves error messages; database constraints keep data correct when a second service, a backfill script, or a manual fix bypasses the application.
- **Model for the questions you must answer and the rules you must keep**, not for the shape of today's screen.
- **One owner per fact.** Every piece of data has one source of truth. Copies are caches, projections, or replicas with a named reconciliation path.

## Requirements

### Choosing a model

- Use a relational model when data has many relationships, needs ad hoc queries, or has invariants that span rows (uniqueness, references, balances). This is the default for business systems.
- Use a document model when an aggregate is read and written as a unit, its size is bounded, and relationships to other aggregates are few. Embed what is owned by and changes with the parent; reference what has an independent life cycle or can grow without bound.
- Use a key-value store (for example Redis) for derived, ephemeral, or coordination data unless its persistence and recovery semantics have been designed as the system of record. See [caching and Redis](caching-and-redis.md).
- Record the decision and its access-pattern evidence in an [ADR](../01-architecture/architecture-decision-records.md) when choosing a second database technology. A second engine adds backup, security, upgrade, and on-call cost.

### Normalization and denormalization

- Normalize relational data to at least third normal form for data that is written and updated. Each fact is stored once, so updates cannot leave contradictory copies.
- Denormalize only for a measured read need (a query plan or latency budget that normalization cannot meet with indexes) or for an intentional historical snapshot. Examples: an order line keeps the price at purchase time, and a reporting table is rebuilt from source data.
- Every denormalized copy MUST name its source, how it is updated (same transaction, trigger, event, or rebuild), the maximum allowed staleness, and how drift is detected and repaired.

### Keys and identity

- Every table or collection MUST have a primary key. Do not rely on row order or a combination of nullable columns.
- Use a surrogate key (identity/sequence, or a time-ordered UUID such as UUIDv7 where distributed generation is needed) for entities whose natural attributes can change. Enforce natural business keys (email per tenant, SKU, invoice number) with separate unique constraints.
- Do not expose sequential internal IDs where enumeration matters. Authorization still MUST check ownership; an unguessable ID is not access control. See [authorization](../06-security/authorization.md).
- In multi-tenant tables, include `tenant_id` in the uniqueness rules that are tenant-scoped (for example `UNIQUE (tenant_id, email)`) and in foreign keys where the engine supports composite keys, so a row cannot reference another tenant's row.

### Constraints

Declare these in the database whenever the engine supports them:

| Rule | Mechanism | Example |
| --- | --- | --- |
| Required value | `NOT NULL` | `email TEXT NOT NULL` |
| Uniqueness | `UNIQUE` constraint or unique index | `UNIQUE (tenant_id, email)` |
| Reference | `FOREIGN KEY` with explicit `ON DELETE` | `REFERENCES customer(id) ON DELETE RESTRICT` |
| Value range or format | `CHECK` | `CHECK (amount_minor >= 0)` |
| Allowed states | `CHECK (status IN (...))`, enum type, or a lookup table with a foreign key | order status |
| Non-overlap | exclusion constraint (PostgreSQL) or a serialized write path | room bookings |
| Document shape | schema validator (MongoDB `$jsonSchema`), `STRICT` tables (SQLite) | required fields and types |

- Choose `ON DELETE` deliberately. `RESTRICT` (or `NO ACTION`) is the safe default; `CASCADE` only where the child has no meaning without the parent and the cascade size is bounded.
- Engine caveats are part of the design. SQLite enforces foreign keys only when `PRAGMA foreign_keys = ON` is set on each connection. MySQL rejects over-long values only in strict SQL mode. The [executable examples](../examples/database-engines/README.md) demonstrate both.

### Money, time, and text

- Store money as an exact type: integer minor units (for example cents) or a fixed-precision `DECIMAL/NUMERIC`, always with an explicit currency code. Never use binary floating point for money.
- Store instants as timezone-aware timestamps in UTC (`timestamptz` in PostgreSQL). Store a calendar date or a local wall-clock time with its IANA time zone when the business meaning is local (a store's opening hours, a birthday).
- Set character set and collation explicitly. Collation decides equality: under MySQL's default `utf8mb4_0900_ai_ci`, `Jose` and `josé` collide in a unique key. Use a binary or case-sensitive collation for tokens, codes, and identifiers that must match exactly.
- Define what `NULL` means for each nullable column (unknown, not applicable, not yet set). Avoid nullable booleans that make three-state logic implicit.

### Deletion and history

- Decide per entity between hard delete, soft delete (`deleted_at`), and archival. Soft delete MUST be applied consistently in queries, unique constraints (for example a partial unique index on live rows), and authorization. It is not erasure; see [backup, recovery, and retention](backup-recovery-and-retention.md).
- Keep an append-only history or audit table where the business must answer "what was true at time T" or "who changed this". Do not rebuild history from logs.

## Recommended practices

- Name tables, columns, and constraints consistently, and name constraints explicitly so errors and migrations are readable (`invoice_amount_nonneg_chk`).
- Model state machines with an explicit status column plus a `CHECK` or lookup table, and enforce allowed transitions in one place in code with an optimistic version check.
- Keep JSON/JSONB columns for genuinely variable attributes with a known reader. Promote fields to typed columns once they are filtered, joined, or constrained.
- For documents, cap array growth (validator `maxItems`, a bucketing pattern, or a child collection) and keep documents well under the engine's size limit.

## Implementation examples

A relational schema that keeps tenant-scoped invariants in the database (PostgreSQL syntax; the same rules apply in other engines with different types):

```sql
CREATE TABLE customer (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id  text   NOT NULL,
    email      text   NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT customer_tenant_email_uq UNIQUE (tenant_id, email),
    CONSTRAINT customer_tenant_id_uq    UNIQUE (tenant_id, id)  -- target for composite FKs
);

CREATE TABLE invoice (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    text   NOT NULL,
    customer_id  bigint NOT NULL,
    amount_minor bigint NOT NULL CONSTRAINT invoice_amount_nonneg_chk CHECK (amount_minor >= 0),
    currency     char(3) NOT NULL CONSTRAINT invoice_currency_chk CHECK (currency ~ '^[A-Z]{3}$'),
    status       text   NOT NULL DEFAULT 'draft'
                 CONSTRAINT invoice_status_chk CHECK (status IN ('draft', 'issued', 'paid', 'void')),
    version      integer NOT NULL DEFAULT 1,
    created_at   timestamptz NOT NULL DEFAULT now(),
    -- The composite FK makes a cross-tenant reference impossible.
    CONSTRAINT invoice_customer_fk FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customer (tenant_id, id) ON DELETE RESTRICT
);
```

Document modeling: an order embeds its bounded line items (read and written together) but references the customer (independent life cycle). A `$jsonSchema` validator with `maxItems` caps growth; see [the MongoDB guide](../14-technology-standards/databases/mongodb.md).

## Anti-patterns

- Validating only in application code ("the API already checks it").
- Entity-attribute-value tables or a single generic JSON column used to avoid designing a schema.
- Storing comma-separated lists in a column instead of a child table or array type with constraints.
- Floating-point money, timestamps without time zone for instants, and implicit collation.
- `ON DELETE CASCADE` across large or business-significant relationships.
- Copying data between services without an owner, staleness budget, or reconciliation job.

## Security considerations

- Classify sensitive columns (personal data, credentials, payment data) in the schema documentation and minimize what is stored. Store password verifiers with a password hashing function, never reversible encryption; see [authentication](../06-security/authentication.md).
- Tenant isolation belongs in keys and constraints as well as queries. Consider row-level security as defense in depth ([database baseline](database-baseline.md#security)).

## Performance considerations

Normalization rarely causes the slow query; missing indexes and unbounded queries usually do. Measure with the engine's plan tools before denormalizing. See [indexing and query performance](indexing-and-query-performance.md).

## Testing requirements

- Test that each important invariant is rejected by the database itself, not only by the API (insert a violating row directly in an integration test).
- Test cross-tenant references and duplicate business keys.
- Run integration tests against the same engine and major version as production; an in-memory substitute does not reproduce constraint, collation, or type behavior.

## AI agent instructions

Before adding a table or collection, find the existing owner of the data and reuse it. Declare constraints for every rule the task states or implies, and name them. Never use floating point for money. State the chosen delete behavior and collation. If a requested model duplicates existing data, name the source of truth and the sync mechanism, or ask.

## Verification checklist

- [ ] Every table or collection has a primary key and named constraints for its business rules.
- [ ] Tenant-scoped uniqueness and references include `tenant_id`.
- [ ] Money, time zone, collation, and `NULL` semantics are explicit.
- [ ] Each denormalized copy has a source, update path, staleness budget, and repair job.
- [ ] Integration tests show the database rejects invalid data on the production engine.

## References

- PostgreSQL documentation, [Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html) and [Date/Time types](https://www.postgresql.org/docs/current/datatype-datetime.html); checked 2026-12-07 against PostgreSQL 19.
- MySQL 9.7 Reference Manual, [Character sets and collations](https://dev.mysql.com/doc/refman/9.7/en/charset.html); checked 2026-12-07.
- SQLite, [Foreign key support](https://www.sqlite.org/foreignkeys.html) and [STRICT tables](https://www.sqlite.org/stricttables.html); checked 2026-12-07.
- MongoDB manual, [Data modeling](https://www.mongodb.com/docs/manual/data-modeling/) and [Schema validation](https://www.mongodb.com/docs/manual/core/schema-validation/); checked 2026-12-07.
- [RFC 9562](https://www.rfc-editor.org/rfc/rfc9562) (UUID formats, including UUIDv7).
- Executable evidence: [database engine examples](../examples/database-engines/README.md).

## Last reviewed

2026-12-07
