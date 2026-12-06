---
id: technology.language.typescript
status: draft
owner: TypeScript Standards Maintainer
last_reviewed: 2026-12-06
next_review: 2027-06-06
---
# TypeScript

## Version context

No project runtime or compiler version is prescribed. Pin the TypeScript compiler and runtime in the project lockfile; check the official release and support notes when selecting an upgrade.

## Recommended architecture and structure

Use domain-oriented modules and explicit application boundaries. For packages, separate public entry points from internal implementation. Keep browser and server code in distinct dependency graphs. Organize larger applications by feature rather than technical layer alone.

## Backend standards mapping

Apply the shared [backend baseline](../../04-backend/backend-baseline.md), [API design](../../04-backend/api-design.md), [data integration](../../04-backend/data-integration.md), [background processing](../../04-backend/background-processing.md), and [observability](../../04-backend/observability.md). TypeScript annotations are erased at runtime, so use runtime schemas at HTTP, message, configuration, and database-decoding boundaries. Derive or test static types against those schemas; do not treat a cast or generated client type as validation.

## Conventions and type safety

Enable strict compiler options, including strict null checking, for new projects; migrate existing projects incrementally. Prefer discriminated unions and narrow types. Keep any/unsafe casts at reviewed interoperability boundaries. Validate data at runtime with schemas; compile-time types do not validate JSON.

## Implementation example

Narrow unknown input before treating it as a request. For complex payloads, prefer a reviewed runtime schema library rather than adding manual checks everywhere.

    type CreateUser = { email: string; role: "member" };
    function parseCreateUser(input: unknown): CreateUser | undefined {
      if (typeof input !== "object" || input === null || !("email" in input) ||
          typeof input.email !== "string" || !("role" in input) || input.role !== "member") {
        return undefined;
      }
      return { email: input.email, role: "member" };
    }

## Dependencies and security

Use one package manager and committed lockfile. Keep dependencies current and review install scripts, provenance, license, and advisories. Avoid dynamic evaluation, unsafe HTML, prototype pollution paths, and secrets in browser bundles.

## Testing and performance

Test pure behavior directly, integration boundaries with realistic serializers, and browser journeys with a small E2E suite. Run formatter, lint, type check, tests, and production build. Profile before optimizing; split browser bundles by route and avoid excessive re-render work.

## Deployment and anti-patterns

Deploy only supported Node.js or browser targets, with source maps and error reporting configured to protect source and customer data. Avoid using types as runtime validation, unbounded generic abstractions, and compiling against a newer runtime than production supports.

## Production readiness

- [ ] Strictness and target runtime are explicit
- [ ] Lockfile, schema validation, tests, and build checks pass
- [ ] Client bundle contains no server secrets
- [ ] Runtime compatibility and source-map privacy are checked

## References

- TypeScript handbook: https://www.typescriptlang.org/docs/handbook/intro.html
- TSConfig reference: https://www.typescriptlang.org/tsconfig/
- Node.js releases: https://nodejs.org/en/about/previous-releases
- Type erasure and runtime behavior: https://www.typescriptlang.org/docs/handbook/2/basic-types.html (reviewed 2026-12-06)

## Last reviewed

2026-12-06
