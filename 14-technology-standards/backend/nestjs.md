---
id: technology.backend.nestjs
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-06-05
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

## References

- NestJS documentation: https://docs.nestjs.com/

## Last reviewed

2026-12-05
