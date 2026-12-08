# Next.js example

Executable evidence for the [Next.js](../../14-technology-standards/frontend/nextjs.md) guide and the action-based forms in the [React](../../14-technology-standards/frontend/react.md) guide. A small App Router application on Next.js 16.5.1 and React 19.3.1: users sign in, list their projects, open one, and create one through a form that works with and without JavaScript; the same data is available through a JSON route handler. State is kept in memory, so nothing needs a database or a network. The browser tests run against a production build (`next build` and `next start`).

Demonstration accounts: `alice`, `bob`, `carol` and `dave`, all with the password `correct horse battery staple`. Carol is used by the lockout test and Dave by the rate-limit test, so the other tests are not affected by them.

## What it contains

| File | What it does |
| --- | --- |
| `lib/server/projects.ts` | The data access layer. Every function checks the session itself (`requireUser()`), another user's project and a missing one both return `null` (the page turns that into a 404), results are data transfer objects without the owner ID, and creation is rate-limited per user (20 a minute). |
| `lib/server/auth.ts` | Opaque session IDs in a `__Host-session` cookie (`HttpOnly`, `Secure`, `SameSite=Lax`, `Path=/`, eight hours). The server keeps only the SHA-256 of each ID, so sign-out revokes the session. Passwords are scrypt hashes compared in constant time, and unknown users are hashed too. Five failures in 15 minutes lock a username (case-insensitive), even against the right password. Deleting the cookie repeats its attributes, because browsers ignore a `__Host-` cookie without `Secure`. |
| `lib/server/state.ts` | Process-wide state on `globalThis` under a `Symbol.for` key, because Next.js can load a module more than once. One instance only. |
| `app/signin/*`, `app/projects/*` | Server Functions (`actions.ts`) that validate their input, return errors and the submitted values to `useActionState`, and redirect on success; `createProjectAction` calls `revalidatePath("/projects")`. The client forms (`SignInForm.tsx`, `ProjectForm.tsx`) take the action as a prop, move focus to the error, link the summary to `useId` field IDs, and disable the button while pending. The projects page checks the session before its `<Suspense>` boundary, and there is no `loading.tsx` (see below). |
| `app/api/projects/route.ts` | `GET` and `POST` for the signed-in user. `POST` refuses an `Origin` other than `APP_ORIGIN` (403, including a missing one), other media types (415), bodies over 16 KiB (413), malformed JSON (400) and invalid or unknown fields (422), and answers 429 with `Retry-After`. Errors are problem details with `Cache-Control: no-store`; data is `private, no-store`. |
| `proxy.ts` | A fresh nonce for each request, put in a `Content-Security-Policy` on the response and on the request (`script-src 'self' 'nonce-…' 'strict-dynamic'`, no `'unsafe-inline'`, `frame-ancestors 'none'`). Visitors to `/projects` without a session cookie get a 303 to sign-in; this is only a shortcut, as the data layer checks again. |
| `next.config.ts` | `poweredByHeader: false` and the fixed headers: `nosniff`, `Referrer-Policy`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`, HSTS. |
| `instrumentation.ts`, `lib/config.ts` | `APP_ORIGIN` is checked when the server starts (an origin only, https except on localhost), and the process exits with status 1 if it is wrong. |
| `lib/validation.ts`, `lib/safe-redirect.ts`, and the other files in `lib/` | Framework-free code: the zod schema (name trimmed, 1 to 80 characters; budget as decimal text converted to cents without floating point, 0.01 to 1,000,000.00; unknown fields refused), the sign-in redirect check, the limiter, the session store, password hashing, problem details, and currency formatting. |

## What the tests check

105 test cases.

| Test file | Checks |
| --- | --- |
| `tests/unit/*.test.ts` (58, `node --test`) | Every validation rule and boundary, including formats such as `1e3`, `12,50` and `.5`, bodies that are not objects, unknown fields, and the fields Next.js adds to form posts; redirect targets such as `//evil.example`, `/\evil.example`, `javascript:`, control characters and long values; the limiter's window and reset; password checks, including a stored hash of the wrong length; session expiry, deletion of expired sessions, altered tokens and revocation; each configuration rule; problem details and cache headers; formatting. |
| `tests/react/forms.test.tsx` (7, Vitest and jsdom) | Both client forms with fake actions: the form data sent, the focused summary and its links, accessible descriptions, kept values, a cleared password, singular and plural headings, the status message, the disabled button while pending (a second click sends nothing), and axe. |
| `tests/e2e/security.spec.ts` (9) | Security headers on pages, the API and the not-found page; no `X-Powered-By`; every script carries the response's nonce and the nonce changes; an injected `onerror` attribute is blocked and reported; immutable caching of build assets; the health route; the proxy's 303; a forged cookie passes the proxy but gets a 307 from the page and a 401 from the API; the `x-middleware-subrequest` header (CVE-2025-29927) changes nothing. |
| `tests/e2e/auth.spec.ts` (11) | Cookie attributes and lifetime, and that scripts cannot read it; the same message for a wrong password and an unknown user; server-side validation of empty fields; returning to the requested page; off-site and tampered return addresses; lockout after five failures, including against the right password and a capitalized username; sign-out revokes the session, so the old cookie fails elsewhere. |
| `tests/e2e/projects.spec.ts` (7) | Each user sees only their projects; another user's project, an unknown ID and a malformed ID all give a 404; with JavaScript, a failed submission focuses the summary and a valid one lands on the new project, and going back shows it in the list; without JavaScript, sign-in and creation work as plain form posts; names are rendered as text; a captured Server Function call replayed from another origin is refused and creates nothing. |
| `tests/e2e/api.spec.ts` (6) | 401 problem details without a session; only the caller's projects, without owner IDs, as private data; 201 with `Location`; 403 for another origin, `Origin: null`, a look-alike origin, no `Origin`, and a cross-site form post; 415, 413, 400 and 422; the 21st creation in a minute gets 429, and the form then shows the limit message. |
| `tests/e2e/accessibility.spec.ts` (5) | axe with WCAG 2.2 AA tags on the public pages, the signed-in pages and the error state; language, titles, one `main` and one `h1`; the skip link; sign-in with the keyboard alone. |
| `tests/e2e/startup.spec.ts` (2) | `next start` without `APP_ORIGIN`, or with a plain-http public origin, exits with status 1 and one JSON log line naming the problem. |

## Run it

Node.js 22.18 or newer (for `node --test` on TypeScript files) and Google Chrome.

```bash
cd examples/nextjs
npm ci
npm audit
npm test     # type check, unit, React, next build, then browser tests
```

`npm test` took about 20 seconds here. Set `PW_EXECUTABLE_PATH` to use another Chromium build, and `PW_NO_SANDBOX=1` when running as root in a container. Set `NEXT_TELEMETRY_DISABLED=1` to turn off the framework's telemetry.

## Recorded result

On 2026-12-08 in a Linux container with Node.js 22.23.5, Next.js 16.5.1, React 19.3.1, zod 4.6.7, TypeScript 7.0.2, Vitest 5.1.2 and Playwright 1.65.2 (Chromium build 1243), all 105 test cases passed and `npm audit` reported no vulnerabilities.

Writing the tests found four problems in the first version of the example:

- **`loading.tsx` hid status codes.** With a loading boundary over `/projects`, a request with a forged cookie got status 200 and a `<meta http-equiv="refresh">` instead of a redirect, and another user's project would have been a 200 page saying "not found". The boundary was removed and the slow part wrapped in `<Suspense>` after the access check.
- **Sign-out left the cookie.** `cookies().delete("__Host-session")` sends an expired cookie without `Secure`, which the browser ignores for a `__Host-` name. The cookie is now overwritten with the same attributes and `maxAge: 0`.
- **A failed configuration check did not stop the server.** Throwing in `register()` is logged, but `next start` keeps listening and answers 500. The example now exits.
- **Unknown fields were reported as a name error**, and only when the name was valid. They now have their own `form` entry.

Sixty-nine deliberate bugs were then each run against the tests. The first run caught 65. Two survivors were checks in the redirect guard (`//` and backslash) that the origin comparison after `new URL()` already covers; they were removed, and mutations of the remaining checks took their place. One survivor was a missing `revalidatePath`, which the test did not observe because it followed a link; going back, which uses the client router cache, shows the difference, and the test now does that. The second run found one more weak test: the relative path `projects` resolves to the default destination anyway, so it now uses `projects/7b2e`. In the final run 68 of 69 were caught. The remaining one is equivalent in Next.js 16.5.1: without the request copy of the CSP, Next.js still found the nonce and added it to every script. The example keeps the request copy because that is what the documentation describes. The bugs covered every validation and redirect rule, the limiter, password and session checks, configuration, headers and the CSP, cookie attributes and deletion, lockout, the data layer's ownership, filtering, DTOs and rate limit, the Server Functions, focus, pending state, kept values and summary links in the forms, the page-level session check, 404s, each route handler check, the start-up exit, the skip link and the page language.

## Limits

- Sessions, rate limits and projects are kept in memory: one instance only. Several instances need a database, a shared store (Redis), a shared cache handler and the same `NEXT_SERVER_ACTIONS_ENCRYPTION_KEY`; none of that is exercised.
- Only Chrome (Chromium) was run; no Firefox, WebKit or screen-reader tests.
- The tests use `http://localhost`. HTTPS, HSTS behaviour and a reverse proxy in front of `next start` were not run.
- Cache Components (`use cache`), ISR, image optimization, `output: "standalone"` and edge runtimes are not used.
- The demonstration accounts are hard-coded with a shared password; use a real identity provider and the [authentication standard](../../06-security/authentication.md).
