---
id: technology.language.javascript
status: draft
owner: JavaScript Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# JavaScript

## Version context

- JavaScript means ECMAScript (standardized yearly by Ecma TC39) plus the host environment: browsers (Web APIs) or a runtime such as Node.js. State which host you target; the language is the same, the APIs are not.
- Node.js on 2026-12-07 (endoflife.date): **26** is the newest line (26.14.0, LTS from 2026-10-28, end of life 2029-04-30), **24** is LTS (24.23.0, end of life 2028-04-30), **22** is in maintenance (22.23.5, end of life 2027-04-30), and 25 and earlier odd-numbered lines are not for production. Use an LTS line in production and set it in `engines`, `.nvmrc` or `.node-version`, and CI.
- For browsers, derive the target from a written [support policy](../../03-frontend/responsive-design-and-browser-compatibility.md) and check feature support (MDN compatibility data, Baseline) before adopting syntax or APIs.
- Typing JavaScript: use JSDoc with `checkJs` through the TypeScript compiler, or migrate to [TypeScript](typescript.md). TypeScript 7.0 reworked JSDoc checking to match `.ts` analysis, so some Closure-style annotations (`@enum`, Closure function types) no longer work. The example type-checks with 7.0.2.
- Tested versions: Node.js 22.23.5, ESLint 10.16.0, `@eslint/js` 10.0.1, TypeScript 7.0.2 (see [language examples](../../examples/languages/README.md)).

## Recommended architecture and structure

- Use ES modules (`"type": "module"`), explicit exports, and feature-oriented folders. Keep platform-specific code in adapters; do not mix browser and server dependencies in one module graph.
- Keep functions small and mostly pure; push I/O to the edges. Prefer a few focused modules to a generic `utils` file.
- Treat all decoded input as `unknown` and validate at the boundary before use; JSDoc types do not check anything at runtime.

## Backend standards mapping

Apply the shared [backend baseline](../../04-backend/backend-baseline.md), [API design](../../04-backend/api-design.md), [data integration](../../04-backend/data-integration.md), [background processing](../../04-backend/background-processing.md), and [observability](../../04-backend/observability.md). For Node.js frameworks see the backend guides. See also [coding standard](../../02-development/coding-standard.md) and [error handling](../../02-development/error-handling.md).

## Conventions and typing

- Use `const` by default, `let` when reassigned, never `var`. Use strict equality (`===`). Enforce with ESLint (`eqeqeq`, `no-var`, `prefer-const`, `no-eval`, `no-implied-eval`, `no-new-func`).
- Be explicit about coercion in money, identifier, and security paths; avoid implicit string-to-number conversion and truthiness checks that conflate `0`, `""`, and `null`.
- Always handle promises: `await` them or return them, and never leave a floating promise. Use `AbortSignal` for cancellation and `AbortSignal.timeout()` for deadlines. Do not mix callbacks and promises.
- Use `Number.isSafeInteger` for identifiers and counters, `BigInt` for large integers, and a decimal library or integer minor units for money; floating point is not exact.
- Compare strings by the unit the rule needs: `.length` counts UTF-16 code units, `[...s].length` code points; use `Intl.Segmenter` for user-perceived characters. Use `Intl` for locale-aware formatting and sorting.
- Run ESLint with the flat config, a formatter (Prettier or the editor's), and JSDoc type checking in CI.

## Dependencies and security

- Commit the lockfile, install with `npm ci`, and review install scripts, provenance, and transitive risk; run `npm audit` and an update service.
- Never use `eval`, `new Function`, or string timers on untrusted data. Do not build HTML or SQL by concatenation. Encode output for its context and keep secrets server-side ([frontend security](../../03-frontend/frontend-security.md)).
- **Prototype pollution:** merging untrusted objects with a naive recursive merge can set properties on `Object.prototype` (the example shows the unsafe merge actually polluting it). Use `Object.create(null)` or `Map` for dictionaries, reject `__proto__`, `constructor`, and `prototype` keys, and use `Object.hasOwn`. `JSON.parse` creates `__proto__` as an ordinary own property, which is why the key check matters when copying.
- Validate and bound untrusted input: size limits, depth limits, and unknown-field rejection.

## Testing and performance

- Use `node:test` (built in) or Vitest. Test domain logic without browser globals; test critical flows in the real runtimes you support. Cover rejected promises, cancellation, and timeouts.
- Use shared vectors when rules are implemented in more than one language (the example runs the same 28 vectors in JavaScript, TypeScript, Python, Go, Rust, Java, C#, and PHP).
- Measure event-loop delay and memory under realistic load; avoid CPU-heavy work on the main thread (use worker threads) and unbounded listeners, queues, and caches.
- Stream large bodies rather than buffering; set timeouts on every outbound request.

## Deployment and anti-patterns

- Declare the runtime and module format, deploy with the lockfile, and run as a non-root user with `NODE_ENV=production`. Handle `SIGTERM` by stopping intake, finishing in-flight work, then exiting. Set `unhandledRejection` handling deliberately and log with context.
- Anti-patterns: floating promises; silent `catch {}`; global mutable state; unvalidated JSON; recursive merge of untrusted data; floating-point money; relying on `==` coercion; running unpinned `npx` tools in CI.

## Production readiness

- [ ] Supported Node.js LTS (or documented browser targets) declared in `engines` and CI; module format explicit.
- [ ] Lint, type check (JSDoc or TypeScript), tests, and audit pass from a clean install.
- [ ] Input boundaries validated; async failures, cancellation, and timeouts handled.
- [ ] No secrets or unsafe dynamic execution reach the client; prototype-pollution paths reviewed.

## Implementation example

```js
/** @param {unknown} value @returns {value is Record<string, unknown>} */
function isRecord(value) {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

export function safeMerge(defaults, overrides) {
  const out = Object.create(null);
  for (const source of [defaults, overrides]) {
    for (const key of Object.keys(source)) {
      if (key === "__proto__" || key === "constructor" || key === "prototype") continue;
      out[key] = source[key];
    }
  }
  return out;
}
```

The parser, the safe and unsafe merge, and their tests are in [`examples/languages/javascript`](../../examples/languages/README.md): 30 passing tests, clean ESLint, and a clean type check. Removing the key guard failed a test; a `var`/`==` file failed lint.

## References

- [MDN JavaScript reference](https://developer.mozilla.org/docs/Web/JavaScript); checked 2026-12-07.
- [ECMAScript specification](https://tc39.es/ecma262/).
- [Node.js documentation](https://nodejs.org/docs/latest/api/) and [releases](https://nodejs.org/en/about/previous-releases).
- [ESLint documentation](https://eslint.org/docs/latest/).
- [OWASP: Prototype Pollution Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Prototype_Pollution_Prevention_Cheat_Sheet.html).
- npm registry data for `eslint` (latest 10.16.0) and `node`, and endoflife.date Node.js data, read 2026-12-07.
- Executable evidence: [language examples](../../examples/languages/README.md).

## Last reviewed

2026-12-07
