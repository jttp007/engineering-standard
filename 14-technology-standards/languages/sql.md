---
id: technology.language.sql
status: draft
owner: Data Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# SQL

## Version context

SQL behavior differs across engines and versions. Record the engine/version and compatibility target; use engine documentation as authority for syntax, isolation, JSON, and indexing.

## Recommended architecture and structure

Keep schema migrations versioned and ordered. Group objects by domain or ownership. Make constraints, keys, nullability, and referential actions explicit. Use views or stored procedures only when they clarify a supported boundary or performance need.

## Conventions and dependencies

Use consistent identifier casing and migration tooling. Parameterize all data values. Treat migration tooling and database drivers as production dependencies with pinned versions and review.

## Implementation example

This illustrative relational schema uses broadly supported syntax; adapt types and identity generation to the selected engine.

    CREATE TABLE user_role (
        user_id BIGINT NOT NULL,
        role_name VARCHAR(32) NOT NULL,
        PRIMARY KEY (user_id, role_name)
    );

## Security and testing

Use least-privilege schemas and separate runtime from migration roles. Never grant arbitrary DDL to application identities. Test migrations against representative prior and target versions, constraints, rollback/forward recovery, and realistic volume. Avoid production PII in test fixtures.

## Performance and deployment

Inspect execution plans and row estimates on representative data. Index measured predicates/order, mindful of write cost. Bound queries and transactions. Deploy schema changes compatible with overlapping app versions; avoid long blocking locks without a planned maintenance strategy.

## Anti-patterns

String-built SQL; SELECT * in stable contracts; implicit casts; unbounded transactions; migrations that combine destructive rewrite and code rollout; relying on application validation for database invariants.

## Production readiness

- [ ] Engine/version and migration sequence are explicit
- [ ] Constraints and parameterized queries protect integrity and injection
- [ ] Plan, locks, query duration, and index cost are reviewed
- [ ] Backup, restore, and migration recovery are tested

## References

- PostgreSQL SQL documentation: https://www.postgresql.org/docs/current/sql.html
- MySQL SQL statements: https://dev.mysql.com/doc/refman/8.4/en/sql-statements.html
- SQLite SQL language: https://www.sqlite.org/lang.html

## Last reviewed

2026-12-05
