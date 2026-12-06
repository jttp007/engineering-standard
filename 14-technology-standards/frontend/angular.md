---
id: technology.frontend.angular
status: draft
owner: Frontend Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Angular

## Version context

Pin Angular CLI/framework and supported Node.js/TypeScript versions as a compatible set. Follow official update and support guidance.

## Architecture and structure

Organize by feature and use standalone components or established modules consistently with the project version. Keep services focused, components presentational where practical, and routing/lazy boundaries aligned to user flows.

## Conventions and dependencies

Use Angular CLI, strict TypeScript, dependency injection, and the framework's template checking. Use RxJS deliberately and document subscription ownership; prefer async pipe/signals or framework-supported cleanup. Lock dependencies.

## Security, testing, performance

Use Angular's sanitization and avoid bypass APIs unless reviewed. Enforce authorization on the server. Test components, services, routing, and critical browser journeys. Review XSRF behavior for cookie auth. Lazy-load substantial routes, avoid change-detection churn, and profile bundle/runtime.

## Deployment and anti-patterns

Deploy an optimized production build with CSP and correct cache headers. Avoid direct DOM manipulation, untrusted bypassSecurityTrust use, nested subscriptions without lifecycle ownership, and oversized shared modules/services.

## Production readiness

- [ ] Framework, CLI, TypeScript, and Node compatibility are verified
- [ ] Strict compiler/template checks and tests run in CI
- [ ] Sanitization bypasses and server authorization are reviewed
- [ ] Bundle, route loading, headers, and browser support are checked

## References

- Angular documentation: https://angular.dev/overview
- Angular security: https://angular.dev/best-practices/security
- Angular update guide: https://angular.dev/update-guide

## Last reviewed

2026-12-05
