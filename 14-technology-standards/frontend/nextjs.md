---
id: technology.frontend.nextjs
status: draft
owner: Frontend Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Next.js

## Version context

Pin Next.js, React, and Node.js compatibility. Review upgrade and caching behavior in official docs for the selected router and release.

## Architecture and structure

Choose App Router or Pages Router deliberately and follow its data and rendering model consistently. Keep server-only data access in server boundaries; isolate interactive client components. Use route handlers for web boundaries, not as a reason to duplicate domain logic.

## Conventions and dependencies

Keep feature code near routes where useful; share domain modules intentionally. Pin dependencies and distinguish server runtime packages from browser bundles. Validate environment configuration at startup.

## Security, testing, performance

Authorize in server-side data access and route handlers; do not trust UI hiding. Keep secrets server-only and review server action exposure, redirects, and cache keys. Test rendered routes, metadata, auth denial, and failure states. Audit cache invalidation and personalized response caching; measure Core Web Vitals and server cold-start/latency.

## Deployment and anti-patterns

Deploy to a compatible Node/serverless/container platform with correct runtime and cache semantics. Avoid caching user-specific data publicly, placing secrets in NEXT_PUBLIC variables, and mixing server/client imports.

## Production readiness

- [ ] Router, runtime, and hosting compatibility are pinned
- [ ] Server authorization and cache isolation are tested
- [ ] Environment secrets do not enter client bundles
- [ ] Route, asset, web-vital, and error behavior is monitored

## References

- Next.js documentation: https://nextjs.org/docs
- Next.js security: https://nextjs.org/docs/app/guides/data-security

## Last reviewed

2026-12-05
