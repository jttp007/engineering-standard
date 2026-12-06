---
id: technology.backend.express
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Express

## Version context

Pin a supported Express major and Node.js LTS runtime. Middleware and error propagation differ by major version; verify the official migration notes.

## Architecture and structure

Separate router modules by API/domain boundary, middleware by cross-cutting concern, and business behavior from route handlers. Keep application construction separate from listening so tests can inject an app.

## Conventions and dependencies

Use async error propagation appropriate to the pinned Express version. Validate configuration once at startup and request payloads at boundaries. Lock dependencies and minimize middleware with broad side effects.

## Security and testing

Use maintained security middleware with explicit configuration, TLS at a trusted proxy, narrow CORS, request size limits, safe cookies, and centralized authz. Test route behavior, error handlers, proxy settings, and unauthorized object access.

## Performance and deployment

Set request and header timeouts, body limits, pool sizes, and graceful shutdown. Avoid blocking the event loop and synchronous work in routes. Deploy behind a configured reverse proxy and trust only known proxy hops.

## Anti-patterns and production readiness

Avoid missing async error handling, route-level duplicated authorization, broad trust proxy settings, and default error pages. Verify middleware order, version-specific error handling, security headers, limits, logs, and health.

## References

- Express documentation: https://expressjs.com/
- Express production security: https://expressjs.com/en/advanced/best-practice-security.html

## Last reviewed

2026-12-05
