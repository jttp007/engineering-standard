---
id: technology.backend.nestjs
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-06
next_review: 2027-06-06
---
# NestJS

## Version context

Pin NestJS modules, Node.js, TypeScript, and adapter versions as a supported set; verify module compatibility during upgrades.

## Architecture and structure

Use modules to express cohesive domain/application capabilities, not one module per trivial class. Keep controllers thin, application services responsible for orchestration, and persistence behind clear boundaries where beneficial.

## Conventions and dependencies

Use dependency injection intentionally and declare module providers explicitly. Use DTO validation with runtime transformation configured carefully; TypeScript interfaces alone disappear at runtime. Lock npm/pnpm/yarn dependencies.

## Security and testing

Apply authentication guards and resource-level authorization consistently. Configure CORS narrowly, validate requests, and use safe serialization. Test providers in isolation and module/HTTP integration with realistic guards and pipes; test unauthorized and tenant-crossing cases.

## Performance and deployment

Choose Express or Fastify based on existing middleware compatibility and measured throughput. Bound body sizes, pools, and background work. Deploy a production build as non-root, validate environment at startup, and implement health/readiness and graceful shutdown.

## Anti-patterns and production readiness

Avoid giant shared modules, service locator access, permissive global guards, and excessive decorator magic. Verify module boundaries, runtime DTO validation, auth tests, adapter compatibility, build, and operational lifecycle.

## Backend standards mapping

Apply the shared [backend baseline](../../04-backend/backend-baseline.md), [API design](../../04-backend/api-design.md), [data integration](../../04-backend/data-integration.md), [background processing](../../04-backend/background-processing.md), and [observability](../../04-backend/observability.md). Keep request parsing/validation in pipes, identity and operation checks in guards/policies, response cross-cutting behavior in interceptors, and error mapping in exception filters. Preserve the framework's middleware/guard/interceptor ordering and verify it with integration tests. Inject request-scoped values only when request scope is necessary; singleton providers must not retain per-request identity.

## References

- NestJS documentation: https://docs.nestjs.com/
- NestJS providers, middleware, pipes, guards, interceptors, exception filters, and lifecycle guides: https://docs.nestjs.com/ (reviewed 2026-12-06)

## Last reviewed

2026-12-06
