---
id: technology.language.typescript
status: draft
owner: TypeScript Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# TypeScript

## Version context

- On 2026-12-07 the latest stable `typescript` is **7.0.2** (npm `latest`; 7.0 was announced 2026-07-08). TypeScript 7 is a native port of the compiler written in Go, with reported full-build speedups of roughly 8 to 12 times. A 7.1 beta and release candidate exist on npm; do not use them in production without a recorded decision.
- Notable 7.0 behavior (from the official announcement): defaults changed (`strict` is on, `module` is `esnext`, `types` is empty so type packages such as `@types/node` must be listed, `rootDir` is `./`); many deprecated options from 6.0 are now errors (`target: es5`, `moduleResolution: node`/`node10`/`classic`, `baseUrl`, `amd`/`umd`/`systemjs` modules, `downlevelIteration`, `esModuleInterop: false`); JavaScript and JSDoc checking was reworked to match `.ts` analysis.
- **TypeScript 7.0 ships no programmatic API.** Tools that need it (typescript-eslint and framework template checkers such as Vue, Svelte, and Angular editors) may still run on 6.0 through the `@typescript/typescript6` compatibility package until the API arrives in 7.1. Check each tool's compatibility before upgrading, and pin the compiler and those tools together.
- Node.js can run `.ts` files directly by stripping erasable types (unflagged in Node 22.18 and later). It does not type-check, and it does not support syntax that needs transformation (enums, namespaces, parameter properties). Use `erasableSyntaxOnly` to keep code within that subset when you rely on it.
- Node.js lines on 2026-12-07 (endoflife.date): 26 (LTS from 2026-10-28, end of life 2029-04-30), 24 (LTS, end of life 2028-04-30), 22 (end of life 2027-04-30). Choose a supported LTS line and set `engines`.
- Tested versions: TypeScript 7.0.2, `@types/node` 22.20.7, Node.js 22.23.5 (see [language examples](../../examples/languages/README.md)).

## Recommended architecture and structure

- Organize by feature and domain, with explicit public entry points per package; keep browser and server code in separate dependency graphs and `tsconfig` projects.
- Put validation at every trust boundary (HTTP, queues, configuration, database decoding, `JSON.parse`). Inside the boundary, use precise types. Types are erased at runtime, so a cast or generated client type validates nothing.
- Represent states as discriminated unions (`{ ok: true, value } | { ok: false, errors }`) rather than optional fields and booleans that allow impossible combinations.
- Use project references or a workspace tool for monorepos; keep one compiler version across packages.

## Backend standards mapping

Apply the shared [backend baseline](../../04-backend/backend-baseline.md), [API design](../../04-backend/api-design.md), [data integration](../../04-backend/data-integration.md), [background processing](../../04-backend/background-processing.md), and [observability](../../04-backend/observability.md). Use a schema library (or hand-written parsers as in the example) at HTTP, message, configuration, and database-decoding boundaries, and test them against shared vectors. See also [type safety](../../02-development/type-safety.md) and [error handling](../../02-development/error-handling.md).

## Conventions and type safety

Recommended compiler options for new code (the example uses them):

```json
{
  "compilerOptions": {
    "target": "es2024", "module": "nodenext", "moduleResolution": "nodenext", "types": ["node"],
    "strict": true, "noUncheckedIndexedAccess": true, "exactOptionalPropertyTypes": true,
    "noImplicitOverride": true, "noFallthroughCasesInSwitch": true,
    "verbatimModuleSyntax": true, "erasableSyntaxOnly": true, "isolatedModules": true
  }
}
```

- Prefer `unknown` to `any`; narrow with type guards. Allow `any` and non-null assertions only at reviewed interoperability boundaries with a comment.
- Use `readonly`, `as const`, and literal unions instead of enums; avoid `namespace` and parameter properties when `erasableSyntaxOnly` is on.
- Do not use type assertions (`as T`) on external data. Use `satisfies` to check a value against a type without widening it.
- Handle `catch` clauses as `unknown`, narrow before use, and preserve the cause (`new Error("msg", { cause })`).
- Return typed results for expected failures; throw for defects. Never use exceptions for ordinary validation.
- Enforce with typescript-eslint (strict type-checked preset) and a formatter; treat type errors as build failures.

## Dependencies and security

- One package manager, a committed lockfile, `npm ci` in CI, exact versions for the compiler and type packages, and `npm audit` (or an equivalent) with triage per [vulnerability management](../../06-security/vulnerability-management.md).
- Review install scripts and provenance of new dependencies; prefer packages that ship their own types.
- Avoid `eval`, `new Function`, and unsafe HTML sinks. Guard against prototype pollution when merging untrusted objects (see the JavaScript example). Never put server secrets in browser bundles ([frontend security](../../03-frontend/frontend-security.md)).
- Bound every external call: deadlines (`AbortSignal.timeout`), response size limits, and `redirect: "error"` or an allow-list, as in the example `fetchJson`.

## Testing and performance

- Use the built-in `node:test` runner or Vitest; test pure functions directly, boundaries with realistic payloads, and a small end-to-end suite. Run type check, lint, tests, and the production build in CI.
- Use **shared test vectors** (JSON) when the same rules exist in several languages or services, so implementations cannot drift. The example runs the same 28 vectors in TypeScript, JavaScript, Python, Go, Rust, Java, C#, and PHP; when they were added, the null and no-break-space vectors found real bugs in the Python and Java parsers.
- Include type-level checks where a type is part of the contract (for example `// @ts-expect-error` lines that must fail to compile).
- Measure before optimizing. Type-check time is mostly a project-structure issue (large include sets, deep conditional types); the native compiler reduces but does not remove it.
- Count text length in the unit the requirement defines: `string.length` counts UTF-16 code units, `[...s].length` counts code points, and neither counts grapheme clusters.

## Deployment and anti-patterns

- Deploy a built artifact for a supported runtime (`tsc` or a bundler output, or type-stripping with a pinned Node version). Keep source maps private or upload them to the error tracker only.
- Pin the Node.js version in `engines`, `.nvmrc`, and CI; do not compile against newer lib types than production supports.
- Anti-patterns: using types as runtime validation; `as` casts on JSON; `any` spreading through a codebase; enums and namespaces under type stripping; ignoring `noUncheckedIndexedAccess`; floating promises; `@ts-ignore` without a reason; publishing without checking `types` and `exports`.

## Production readiness

- [ ] Supported TypeScript major pinned with tools that need its API (typescript-eslint, template checkers); `strict` and the extra safety flags on.
- [ ] External data parsed by validators with tests (shared vectors where rules are shared).
- [ ] `engines` and CI use a supported Node.js LTS line.
- [ ] Lockfile, audit, lint, type check, tests, and build pass in CI.
- [ ] Timeouts and size limits on outbound calls; no secrets in client bundles; source maps handled deliberately.

## Implementation example

```ts
export type FieldError = { readonly field: string; readonly code: string };
export type Result<T> = { readonly ok: true; readonly value: T } | { readonly ok: false; readonly errors: readonly FieldError[] };

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

export function parseCreateUser(input: unknown): Result<CreateUser> {
  if (!isRecord(input)) return { ok: false, errors: [{ field: "$", code: "not_object" }] };
  // ...check each field, reject unknown fields, return all errors in a fixed order
}
```

The full parser, a bounded `fetchJson`, and their tests are in [`examples/languages/typescript`](../../examples/languages/README.md): 33 passing tests plus a clean `tsc --noEmit`. A deliberate change that allowed an `admin` role was rejected by the compiler, and a change that counted UTF-16 units failed a shared vector.

## References

- [TypeScript documentation](https://www.typescriptlang.org/docs/); checked 2026-12-07.
- [Announcing TypeScript 7.0](https://devblogs.microsoft.com/typescript/announcing-typescript-7-0/).
- [TSConfig reference](https://www.typescriptlang.org/tsconfig/).
- [Node.js: Running TypeScript natively](https://nodejs.org/api/typescript.html) and [releases](https://nodejs.org/en/about/previous-releases).
- [typescript-eslint](https://typescript-eslint.io/).
- npm registry data for `typescript` (latest 7.0.2), read 2026-12-07; endoflife.date Node.js data, read 2026-12-07.
- Executable evidence: [language examples](../../examples/languages/README.md).

## Last reviewed

2026-12-07
