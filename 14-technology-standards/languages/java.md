---
id: technology.language.java
status: draft
owner: Java Standards Maintainer
last_reviewed: 2026-12-06
next_review: 2027-06-06
---
# Java

## Version context

Select a currently supported JDK release and record the vendor and support policy. Java SE 25 was an Oracle LTS release on 2026-12-06; support and licensing vary by JDK vendor and distribution. Check the selected vendor's release cadence and updates before upgrading.

## Recommended architecture and structure

Use standard Maven or Gradle project conventions and package by domain/capability. Keep framework and persistence details outside core rules where changeability warrants it. Use modules only when they enforce a real boundary.

## Conventions

Use generics, nullness annotations or validated types to make contracts explicit. Prefer immutable values and composition. Treat checked versus unchecked exceptions consistently with recovery expectations; do not wrap every exception without adding context.

## Implementation example

Bind values with a prepared statement. Parameter placeholders and types must match the selected driver.

    try (PreparedStatement statement =
             connection.prepareStatement("SELECT id FROM users WHERE id = ?")) {
        statement.setLong(1, userId);
        try (ResultSet rows = statement.executeQuery()) {
            if (rows.next()) {
                return rows.getLong("id");
            }
        }
    }

## Dependencies and security

Use a dependency BOM or centrally managed versions where the platform supports it; lock and scan dependency inputs. Configure TLS, serialization, deserialization filters where relevant, and least-privilege runtime identities. Validate input and avoid unsafe native or reflective access.

## Testing and performance

Use JUnit or the project standard, with integration tests against actual database and messaging semantics. Test concurrency and transaction boundaries. Profile allocation, GC, thread pools, and latency before tuning; virtual threads are not a replacement for bounded downstream capacity.

## Deployment and anti-patterns

Produce a traceable JAR or image, set memory/container limits, and handle readiness and graceful shutdown. Avoid giant service classes, static service locators, unbounded executors, and framework coupling in domain rules.

## Production readiness

- [ ] JDK support, build tool, and dependency versions are explicit
- [ ] Tests cover business and persistence boundaries
- [ ] Thread, connection, and memory bounds match deployment limits
- [ ] Artifact, identity, health, and shutdown are verified

## Backend standards mapping

Apply the shared [backend baseline](../../04-backend/backend-baseline.md), [API design](../../04-backend/api-design.md), [data integration](../../04-backend/data-integration.md), [background processing](../../04-backend/background-processing.md), and [observability](../../04-backend/observability.md). Keep transaction ownership near the application operation, use bounded executors/connection pools, propagate deadlines/cancellation where the client API supports them, and use try-with-resources for I/O. Virtual threads simplify thread-per-task code but do not increase database, broker, or remote-service capacity.

## References

- Java learning and API docs: https://dev.java/learn/
- Java release cadence: https://www.oracle.com/java/technologies/java-se-support-roadmap.html
- OpenJDK: https://openjdk.org/
- Oracle Java SE support roadmap checked 2026-12-06: https://www.oracle.com/java/technologies/java-se-support-roadmap.html

## Last reviewed

2026-12-06
