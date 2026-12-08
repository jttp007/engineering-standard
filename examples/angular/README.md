# Angular example

Executable evidence for the [Angular](../../14-technology-standards/frontend/angular.md) guide. A single-page app on Angular 22.3.2, zoneless and standalone, with signals, Signal Forms and `httpResource`: a project list, a project page with HTML notes from the API, and a form to create a project. It speaks the same API as the [Vue](../vue/README.md), [Next.js](../nextjs/README.md) and [SvelteKit](../sveltekit/README.md) examples; there is no server-side API here, so component tests answer requests with `HttpTestingController` and browser tests with `page.route`. The browser tests run against the production build served by `server.ts`, a small static host that sends a strict Content Security Policy with Trusted Types enforced.

## What it contains

| File | What it does |
| --- | --- |
| `src/app/api.ts` | The only module that knows the API: `httpResource` for the list and for one project (cancelled when the ID changes or the page goes away), a `ProjectsApi` service for creating a project, a 10-second `timeout` on every request, IDs encoded into paths, responses checked with Zod through `parse`, and failures turned into `network`, `timeout`, `http` or `invalid-response` errors with a message to show. 422 problem details become name and budget errors only. It sets `z.config({ jitless: true })`; see the findings. |
| `src/app/app.config.ts` | `provideHttpClient` (fetch is the default in Angular 22) with the XSRF cookie and header named; the router with component input binding. |
| `src/app/app.ts` | A skip link; focus moves to `<main>` after client-side navigations but not on the first load; page titles come from the routes. |
| `src/app/pages/new-project-page.ts` | Signal Forms (`form`, `validate`, `submit`, `[formField]`) with the server's rules (`src/app/validation.ts`, shared with the other examples); `aria-invalid` and `aria-describedby` bound by hand, because Signal Forms set neither; errors shown after a field is left or the form is submitted; an error summary that takes focus; server field errors returned from the submit action so they appear on the fields; a status message for other failures; the button disabled while saving, and `submit()` ignores a second submission. |
| `src/app/pages/project-page.ts` | Notes bound with `[innerHTML]`, so Angular's sanitizer cleans them. There is no `bypassSecurityTrust*` call anywhere. |
| `src/app/app.routes.ts` | Lazy-loaded routes with titles and a catch-all route. |
| `angular.json` | Production build with `inlineCritical: false` (see the findings), no source maps, hashed file names, and bundle budgets. |
| `server.ts` | What the host must do: CSP `script-src 'self'; style-src 'self'; …; require-trusted-types-for 'script'; trusted-types angular angular#bundler`, `nosniff`, immutable caching for hashed files only, `index.html` for client routes with `no-cache`, 404 for missing files, no path outside the build folder, GET and HEAD only. |

## What the tests check

71 test cases.

| Test file | Checks |
| --- | --- |
| `src/app/api.spec.ts` (8, Vitest through `ng test`) | The request body, deadline and checked answer; schema failures are errors, not data; 422 field errors limited to name and budget; network failure; the XSRF token sent on a same-origin POST only, not on GET, an absolute cross-origin URL or a protocol-relative URL; the ID encoded into the path; timeout told apart from network failure; messages for other failures. |
| `src/app/pages/projects-page.spec.ts` (4) | Loading, then links and formatted budgets; error with a retry that sends a new request; the empty state; an answer that fails the schema is not shown. |
| `src/app/pages/project-page.spec.ts` (5) | Notes through the sanitizer (markup kept; script, handlers, `style`, `iframe`, `form`, `svg` and `javascript:` links removed); 404 shown as not found; an answer that fails the schema; the previous request cancelled when the ID changes; the request cancelled when the page goes away. |
| `src/app/pages/new-project-page.spec.ts` (6) | Nothing reported before the user acts, a field's error after it is left, the summary only after submission; the rules checked before sending, the focused summary, its links, `aria-invalid` and descriptions, kept values, and axe; the parsed input sent and the new project opened; server field errors in the fields and the summary; other failures as a status message, cleared on the next attempt; the disabled button and the ignored second submission. |
| `src/app/app.spec.ts` (1) | Titles after navigation; focus on `<main>` after a client-side navigation but not on the first; the skip link keeps the URL; the catch-all route. |
| `tests/node/validation.test.ts` (25, `node --test`) | The shared validation rules. |
| `tests/node/build.test.ts` (5) | A production build: no source maps; every script and style name hashed; no inline script, style or event handler in `index.html`; no JIT compiler and no `Function(...)` call other than Zod's empty probe, and no `eval`; the initial script under 300 kB and each route in its own chunk. |
| `tests/node/server.test.ts` (6) | The host's headers, CSP and Trusted Types directives, caching, 404s, path traversal, methods and malformed paths. |
| `tests/e2e/app.spec.ts` (11, Playwright) | The app runs with Trusted Types enforced and no CSP violations; loading, error with retry, and success; the empty state; leaving a page aborts its request; a request that never answers ends at the deadline (with Playwright's clock); creating a project with the keyboard sends the XSRF token from the cookie, then title and focus follow; server validation errors focused and linked, with axe; hostile notes sanitized, with and without the CSP; deep links and not-found pages; axe on every page and the skip link as the first stop on a deep link. |

## Run it

Node.js `^22.22.3 || ^24.15.0 || >=26.0.0` and Google Chrome.

```bash
cd examples/angular
npm ci
npm audit
npm test     # ngc and tsc type checks, ng test (Vitest), node --test (including a build), then build, serve and browser tests
```

Set `PW_EXECUTABLE_PATH` to use another Chromium build, and `PW_NO_SANDBOX=1` when running as root in a container.

## Recorded result

On 2026-12-08 in a Linux container with Node.js 22.23.5, Angular 22.3.2 (`@angular/build` and `@angular/cli` 22.3.0), TypeScript 6.0.3, Vitest 5.1.2, jsdom 31.0.1, Zod 4.6.7 and Playwright 1.65.2 (Chromium build 1243), all 71 test cases passed from a clean install, `ngc` with `strictTemplates` reported no errors, and `npm audit` reported no vulnerabilities. Angular 22 accepts TypeScript `>=6.0 <6.1` only. The initial script is 276 kB before compression (75 kB compressed); Zod is the largest lazy chunk at 429 kB (78 kB compressed).

Findings from writing the tests:

- **Zod's probe trips Trusted Types.** On the first object parse Zod 4 runs `new Function("")` inside `try` to see whether it may generate code. The error is caught, but with Trusted Types enforced Chrome logs a Trusted Types violation and the CSP reports it. `z.config({ jitless: true })` skips the probe; a browser test fails without it.
- **Angular's sanitizer is a broad allow-list.** It removed `<script>`, event handlers, `style`, `iframe`, `form` and `svg`, and turned `javascript:` links into `unsafe:javascript:`, but it kept `class`, `data:` links, and `<img>` with a remote `src`. Only the CSP's `img-src` stopped the request to the tracking image; with the CSP switched off it loaded. While the sanitizer parses markup with event handlers, Chrome reports inline-handler violations although nothing runs, as with DOMPurify in the Vue example.
- **A bypass fails under Trusted Types.** With `bypassSecurityTrustHtml` on the notes and no `angular#unsafe-bypass` in the policy, the notes did not render at all, so Trusted Types turns an unreviewed bypass into a visible failure.
- **The first hashed-name pattern was wrong.** Angular's eight-character hashes can contain `-` (`chunk-DpJgYD-R.js`); the host's first pattern missed those and served them with `no-cache`. The build test caught it.
- **Critical CSS inlining needs inline code.** With `inlineCritical` on (the default), the build adds an inline `<style>`, loads the stylesheet with `media="print"`, and adds an inline `<script>` that switches it to `all`. Under `script-src 'self'; style-src 'self'` both are blocked, so the stylesheet would stay on `print` and the page would render unstyled. The example turns it off; Angular's other route is `security.autoCsp` or a nonce.
- **`#id` links and `<base href="/">`.** A plain `href="#main"` resolves against the base URL and leaves the current route, so the skip link and the summary links move focus themselves; tests check the URL does not change.
- **Bundle budgets catch the JIT compiler.** Importing `@angular/compiler` in `main.ts` raised the initial bundle to 793 kB and failed the build against the 400 kB budget.

Forty-seven deliberate bugs were run. The first run caught 44. The three survivors led to new tests: a project answer that fails the schema, and nothing reported before the user acts (which caught both the summary shown before submission and errors shown before a field is left). Those three were then caught. Among those caught on the first run: the XSRF header renamed in the app's configuration, the Zod probe left on, critical CSS inlining switched back on, the JIT compiler shipped, and the sanitizer bypassed.

## Limits

- No server-side rendering or hydration; the SSR advisories listed in the guide are not exercised.
- No API: authentication, cookies other than the XSRF cookie, and server-side checks are covered by the server-rendered examples.
- `server.ts` stands in for the production host or CDN; only Chromium, over HTTP on localhost.
- No Angular CDK, Material, NgRx or internationalisation.
