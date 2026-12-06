---
id: technology.backend.spring-boot
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Spring Boot

## Version context

Pin Spring Boot, Spring Framework, Java, build tool, and dependency BOM as a compatible set. Consult official supported versions and migration notes.

## Architecture and structure

Package by domain capability; keep controllers as transport adapters and transactions near application operations. Use dependency injection with clear composition. Choose MVC or reactive stack according to workload and team capability; do not mix blocking calls into reactive paths.

## Conventions and dependencies

Use Maven or Gradle with managed dependency versions and reproducible wrapper. Validate configuration at startup. Keep persistence entities distinct from public API contracts where semantics differ.

## Security and testing

Use Spring Security filter chain and method/object authorization explicitly. Validate request data, protect CSRF according to session/token model, and avoid exposing actuator endpoints publicly. Test security rules, transactions, integration contracts, and migration compatibility.

## Performance and deployment

Bound thread pools, database connections, and outbound calls; use actuator health carefully. Measure JVM memory/GC, startup, and query behavior under container limits. Package a traceable JAR or image and support graceful shutdown.

## Anti-patterns and production readiness

Avoid field injection, giant service classes, permissive security matchers, blocking calls in reactive endpoints, and public debug/management endpoints.

## References

- Spring Boot documentation: https://docs.spring.io/spring-boot/index.html
- Spring Security: https://docs.spring.io/spring-security/reference/

## Last reviewed

2026-12-05
