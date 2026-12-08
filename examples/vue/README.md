# Vue example

Executable evidence for the [Vue](../../14-technology-standards/frontend/vue.md) guide. A single-page app on Vue 3.5.47 and Vue Router 5.6.1, built with Vite 8: a project list, a project page with HTML notes from the API, and a form to create a project. There is no server in this example; the API is the contract used by the [Next.js](../nextjs/README.md) and [SvelteKit](../sveltekit/README.md) examples, faked in component tests and answered by `page.route` in the browser tests. The browser tests run against `vite build` and `vite preview`, which sends a strict Content Security Policy.

## What it contains

| File | What it does |
| --- | --- |
| `src/api.ts` | The only module that calls the server: `credentials: "same-origin"`, a 10-second deadline combined with the caller's `AbortSignal`, IDs encoded into paths, responses checked with Zod, and failures turned into `network`, `timeout`, `http` or `invalid-response` errors with a message the UI can show. A 404 for one project is `null`; 422 problem details become field errors (name and budget only). The caller's own cancellation passes through unchanged. |
| `src/composables/useAsync.ts` | Loading, success and error states with one request in flight: `reload()` cancels the previous request, late answers and late failures from it are ignored, and leaving the component cancels it. |
| `src/components/ProjectForm.vue` | `v-model` on one `reactive` object; the server's validation rules (`src/validation.ts`, shared with the other examples) for fast feedback; an error summary with links to `useId()` field IDs that takes focus; server field errors shown the same way; a status message for other failures; the button disabled and a second submission ignored while pending. |
| `src/components/SafeHtml.vue`, `src/sanitize.ts` | The only `v-html`, given DOMPurify output with an allow-list of tags, `href` only, and `http`, `https`, `mailto` or relative URLs only. |
| `src/App.vue`, `src/router.ts` | A skip link; `document.title` set after each navigation; focus moved to `<main>` after client-side navigations but not on the first load. A comment in the router says route guards are not security. |
| `src/main.ts` | Provides the API (so tests can provide a fake) and reads `VITE_API_BASE`, the only environment variable in the bundle. |
| `vite.config.ts` | No source maps in the build; `vite preview` sends `default-src 'self'; script-src 'self'; style-src 'self'; …` and `nosniff`. |

## What the tests check

70 test cases.

| Test file | Checks |
| --- | --- |
| `tests/unit/api.test.ts` (7, Vitest) | Credentials and signal; schema failures are errors, not data; 404 is `null` and other statuses are errors; ID encoding; the request body and the mapping of 422 field errors; network failure and deadline told apart; the caller's cancellation passes through. |
| `tests/unit/useAsync.test.ts` (5) | Loading to success; error messages (a generic one for unknown errors); reload cancels the earlier request and its late answer is ignored; a late failure from a cancelled request is ignored; leaving cancels. |
| `tests/unit/sanitize.test.ts` (12) | Allowed markup kept; `onerror`, `<script>`, `javascript:` and `data:` URLs, `style`, `class` and `onclick`, `iframe`, `svg`, `form`, `ftp:` and `tel:` removed; the component renders only sanitized markup. |
| `tests/unit/ProjectForm.test.ts` (5) | Local validation before sending, the focused summary, links, `aria-invalid` and descriptions, kept values, and axe; parsed input sent and the created event; server field errors; failures without field errors in the status message, and old errors cleared; the disabled button and the ignored second submission. |
| `tests/unit/App.test.ts` (1) | Titles after each navigation; focus moves to `main` after a client-side navigation but not on the first one; the catch-all route. |
| `tests/node/validation.test.ts` (25, `node --test`) | The shared validation rules. |
| `tests/node/build.test.ts` (5) | A build with `VITE_API_BASE` and an unprefixed `DATABASE_PASSWORD`: only the first reaches the bundle; no source maps; hashed asset names; no inline script or style in `index.html`; no `Function(...)` call other than Zod's guarded empty probe, and no `eval`, which shows the runtime-only Vue build is used. |
| `tests/e2e/app.spec.ts` (10, Playwright) | The app runs under the strict CSP with no violations; loading, error with retry, and success; the empty state; leaving a page aborts its request; creating a project with the keyboard, then title and focus after navigation; server validation errors focused and linked, with axe; hostile notes sanitized, with and without the CSP; deep links and not-found pages; axe on every page and the skip link as the first stop on a deep link. |

## Run it

Node.js 22.18 or newer and Google Chrome.

```bash
cd examples/vue
npm ci
npm audit
npm test     # vue-tsc, Vitest, node --test (including a build), then build, preview and browser tests
```

Set `PW_EXECUTABLE_PATH` to use another Chromium build, and `PW_NO_SANDBOX=1` when running as root in a container.

## Recorded result

On 2026-12-08 in a Linux container with Node.js 22.23.5, Vue 3.5.47, Vue Router 5.6.1, Vite 8.4.2, `@vitejs/plugin-vue` 6.1.1, Vitest 5.1.2, Vue Test Utils 2.6.0, DOMPurify 3.5.1, `vue-tsc` 3.4.1, TypeScript 6.0.3 and Playwright 1.65.2 (Chromium build 1243), all 70 test cases passed, `vue-tsc` reported no errors, and `npm audit` reported no vulnerabilities. That last result needs an override: Vue Test Utils 2.6.0 depends on `js-beautify` 2.0.3, whose `glob` 13 and `editorconfig` 3 pull in `minimatch` releases with moderate advisories (GHSA-qxr8-q827-836c, GHSA-c6wh-w8c3-cv3g, GHSA-g3hv-75wg-m249 and GHSA-c859-jr93-m5j4). `package.json` overrides them to `glob` 14.0.8 and `editorconfig` 4.0.3, which use `minimatch` 11.0.11. `js-beautify` loads both packages only in its command-line tool, which the tests never run, so the override changes nothing the tests use; remove it once `js-beautify` widens its ranges. `vue-tsc` 3.4.1 did not start with TypeScript 7.0.2: it resolves `typescript/lib/tsc`, which TypeScript 7 does not export.

Two findings from writing the tests:

- **Chrome reports a CSP violation while DOMPurify sanitizes markup with an event handler**, although the handler never runs: with the CSP bypassed, the injected `onerror` still did not run, so the sanitizer is what protects the page. The test accepts only that kind of report and checks the handler did not run both ways.
- **Focus moved on the first load of a deep link.** The first version skipped the first navigation by checking for an undefined previous route, which never happens: the router's first navigation comes from `START_LOCATION` (`/`), so opening `/projects/new` directly moved focus into `<main>` and past the skip link. It now checks `START_LOCATION`, and both the component test and a browser test open a deep link first.

Thirty-nine deliberate bugs were run. The first run caught 34. One survivor was the focus bug above. Three led to stronger tests: two URL schemes that DOMPurify allows by default but this allow-list does not, a CSP check that rejects `unsafe-inline` and `unsafe-eval`, and a runtime-only check that finds the minified `Function("Vue", code)` the full build contains (the first check looked for `new Function(`, which the minifier rewrites). One was dropped as equivalent: widening `envPrefix` to `DATABASE_` ships nothing here, because Vite inlines only the variables the code reads. In the final run all 38 were caught.

## Limits

- No server: the API is faked, so authentication, cookies and CSRF are covered by the server-rendered examples, not here.
- `vite preview` stands in for the production host; the real host must send the same CSP and fall back to `index.html` for client routes.
- Only Chromium; no Pinia store, lazy-loaded routes, or Nuxt.
