# SvelteKit example

Executable evidence for the [Svelte and SvelteKit](../../14-technology-standards/frontend/svelte.md) guide. A small application on SvelteKit 3.5.1, Svelte 5.60.2 and `adapter-node`, matching the [Next.js example](../nextjs/README.md). Users sign in, list their projects, open one, and create one through a form that works with and without JavaScript; the same data is available through a JSON endpoint. State is kept in memory. The browser tests run against the built server (`vite build`, then `node build`).

Demonstration accounts: `alice`, `bob`, `carol` and `dave`, all with the password `correct horse battery staple`. Carol is used by the lockout test and Dave by the rate-limit test.

## What it contains

| File | What it does |
| --- | --- |
| `vite.config.ts` | SvelteKit 3 has no `svelte.config.js`; the `sveltekit()` plugin takes the adapter, a CSP in `mode: "auto"` (nonces for rendered pages, no `'unsafe-inline'`, plus the hash of the route announcer's style attribute with `'unsafe-hashes'`), and `csrf.trustedOrigins: []`. |
| `src/hooks.server.ts` | `init` checks `ORIGIN` before the server listens; `handle` looks up the session for the navigation and adds the security headers and `Cache-Control: private, no-store` to responses that have none; `handleError` logs unknown errors with a reference and returns only a generic message and the reference. |
| `src/lib/server/projects.ts`, `auth.ts`, `guard.ts` | The data layer. Every function reads the session cookie itself through `getRequestEvent()`; another user's project and a missing one are both `null`; results carry no owner ID; creation is rate-limited per user. Sessions are opaque IDs in a `__Host-session` cookie set with an explicit `secure: true` and deleted with the same options; five failed sign-ins lock a username. `orSignIn` turns a missing session into a 303 to sign-in. |
| `src/routes/**/+page.server.ts` | `load` functions return display fields only; form actions validate, answer `fail(400/422/429, …)`, and redirect with 303 on success. The project page answers 404 through `error(404)`. |
| `src/routes/**/+page.svelte` | Forms with `use:enhance`: the button is disabled while pending, focus moves to the error after `await tick()`, failed submissions keep the typed text (`update({ reset: false })`), inputs use `defaultValue` so hydration does not overwrite early typing, and IDs come from `$props.id()`. |
| `src/routes/api/projects/+server.ts` | `GET` and `POST` with the same checks as the Next.js route handler, including its own `Origin` check, because SvelteKit's CSRF check covers form content types only. |
| `src/app.html` | The default template's `style="display: contents"` is replaced by a class, so `style-src 'self'` needs no exception for it. |
| `src/lib/*.ts` | The framework-free modules shared with the Next.js example: validation, the redirect check, the limiter, the session store, password hashing, problem details, formatting; `config.ts` checks `ORIGIN`. |

## What the tests check

102 test cases.

| Test file | Checks |
| --- | --- |
| `tests/unit/*.test.ts` (58, `node --test`) | The same rules as in the Next.js example: validation boundaries, redirect targets, the limiter, passwords, sessions, configuration (`ORIGIN`), problem details, formatting. |
| `tests/e2e/security.spec.ts` (11) | The CSP and security headers; `private, no-store` on pages; every rendered script carries the response's nonce and the nonce changes; headers on endpoints and the not-found page; immutable caching of `/_app/immutable/`; no CSP violations while signing in and an injected `onerror` attribute blocked; the health endpoint; 303 to sign-in without a session or with a forged cookie, and 401 from the API; `__data.json` gives a redirect without a session, display fields only (no `ownerId`, no `budgetMinor`) for the list, and a 404 for another user's project; SvelteKit's 403 for cross-origin form posts to an action and to an endpoint; an unparseable multipart body gives a 500 page with a reference and no error detail. |
| `tests/e2e/auth.spec.ts` (11) | Cookie attributes and lifetime; one message for a wrong password and an unknown user, focused; server-side validation; returning to the requested page; off-site and tampered return addresses; signed-in users skip the sign-in page; lockout, including the right password and a capitalized name; sign-out revokes the session on the server. |
| `tests/e2e/projects.spec.ts` (8) | Each user sees only their projects; 404 for another user's, an unknown and a malformed ID; an enhanced failure focuses the summary, keeps the input, sets `aria-invalid` and descriptions, and its links move focus; a valid project lands on its page and going back shows it in the list; without JavaScript, sign-in and creation work as plain posts; names render as text; an enhanced failure answers 422; text typed before the scripts load survives hydration. |
| `tests/e2e/api.spec.ts` (6) | The same endpoint contract as the Next.js example: 401, private data without owner IDs, 201 with `Location`, 403 for other or missing origins, 415, 413, 400, 422, and 429 with `Retry-After` shared with the form. |
| `tests/e2e/accessibility.spec.ts` (6) | axe with WCAG 2.2 AA tags on public and signed-in pages and the error state; language, titles, landmarks; the skip link; keyboard-only sign-in; the route announcer reads the new title after a client-side navigation and stays visually hidden. |
| `tests/e2e/startup.spec.ts` (2) | `node build` without `ORIGIN`, or with plain http on a public host, exits with status 1 before listening. |

## Run it

Node.js 22.18 or newer and Google Chrome.

```bash
cd examples/sveltekit
npm ci
npm audit
npm test     # svelte-check, unit, vite build, then browser tests
```

Set `PW_EXECUTABLE_PATH` to use another Chromium build, and `PW_NO_SANDBOX=1` when running as root in a container.

## Recorded result

On 2026-12-08 in a Linux container with Node.js 22.23.5, SvelteKit 3.5.1, Svelte 5.60.2, `@sveltejs/adapter-node` 6.0.7, Vite 8.4.2, `svelte-check` 4.7.9, TypeScript 6.0.3 and Playwright 1.65.2 (Chromium build 1243), all 102 test cases passed, `svelte-check --fail-on-warnings` reported nothing, and `npm audit` reported no vulnerabilities.

Writing the tests found three problems in the first version:

- **Hydration erased typed input.** The first browser runs failed intermittently: the sign-in field was bound with `value={form?.username ?? ""}`, and when hydration finished after the test had typed, the username was cleared and the browser's `required` check stopped the submission. The inputs now use `defaultValue`, and a test holds the scripts back to check it.
- **The default `app.html` breaks a strict CSP.** Its `style="display: contents"` wrapper is an inline style; it is now a class.
- **The route announcer was not hidden.** SvelteKit hides it with a style attribute, which `style-src 'self'` blocks, so page titles would appear on screen after navigation. Its hash is now allowed with `'unsafe-hashes'`, and a test checks the announcer is 1 by 1 pixel and reads the title.

Forty-nine deliberate bugs were run against the tests. The first run caught 44. Four survivors led to stronger tests: the list's `__data.json` is checked for owner IDs, `aria-describedby` and both summary links are checked in the browser, and a test now reaches `handleError` with a body that cannot be parsed. The fifth, making the data layer read `locals.user` instead of the cookie, changes nothing observable because `handle` sets `locals.user` from the same cookie in the same request; reading the cookie again is defence in depth. In the final run 48 of 49 were caught. Among those caught: deleting the cookie with `{ path: "/" }` only, which on localhost leaves out `Secure` so the browser keeps the cookie; trusting all origins; `mode: "hash"`, which breaks the nonce check; and dropping the announcer's hash.

## Limits

- In-memory state: one instance only.
- Only Chromium, over HTTP on localhost; `adapter-node` behind a proxy (`PROTOCOL_HEADER`, `XFF_DEPTH`) was not run.
- No prerendered pages, so the hash side of `mode: "auto"` is not exercised.
- Remote functions (experimental in SvelteKit 3) are not used.
- No Svelte component tests: the forms are tested in the browser only.
