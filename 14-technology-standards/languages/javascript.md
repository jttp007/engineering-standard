---
id: technology.language.javascript
status: draft
owner: JavaScript Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# JavaScript

## Version context

Declare supported browser or Node.js versions from product requirements and pin the server runtime. Consult current compatibility tables and official runtime support before adopting syntax or APIs.

## Recommended architecture and structure

Use ES modules and explicit feature boundaries. Keep platform-specific code at adapters and avoid mixing browser and server dependencies. Prefer a small application organized around behavior over a large collection of generic utility modules.

## Conventions and typing

Use a formatter and linter consistently; use JSDoc and static analysis where TypeScript adoption is not practical. Prefer const, narrow scope, explicit async flow, and validated data shapes. Avoid implicit coercion in security- or money-sensitive paths.

## Implementation example

Treat decoded JSON as unknown data and check the shape at the boundary before using it.

    function isCreateUser(value) {
      return typeof value === "object" && value !== null &&
        "email" in value && typeof value.email === "string" &&
        "role" in value && value.role === "member";
    }

## Dependencies and security

Commit the selected package-manager lockfile, use maintained packages, and review install scripts and transitive dependency risk. Do not use eval or Function on untrusted data. Encode output, sanitize reviewed rich HTML, protect cookie-authenticated changes from CSRF, and keep secrets server-side.

## Testing and performance

Test domain logic without browser globals; cover integration and critical flows in actual supported runtimes. Handle promise rejection and cancellation. Measure event-loop delay and memory under representative load; avoid blocking CPU work and unbounded listeners.

## Deployment and anti-patterns

Declare the runtime and module format. Use a supported LTS Node.js release for servers and documented browser targets for clients. Avoid callback/promise mixtures, floating dependency versions, global mutable state, and silent catch blocks.

## Production readiness

- [ ] Runtime/browser support and module format are explicit
- [ ] Lint, tests, dependency review, and production build are reproducible
- [ ] Input/output boundaries and async failures are handled
- [ ] No secret or unsafe dynamic execution reaches the client

## References

- MDN JavaScript: https://developer.mozilla.org/docs/Web/JavaScript
- Node.js documentation: https://nodejs.org/docs/latest/api/
- Node.js releases: https://nodejs.org/en/about/previous-releases

## Last reviewed

2026-12-05
