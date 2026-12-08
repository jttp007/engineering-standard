---
id: technology.frontend.nextjs
status: draft
owner: Frontend Standards Maintainer
last_reviewed: 2026-12-08
next_review: 2027-06-08
---
# Next.js

## Version context

Checked 2026-12-08:

- **Supported releases.** The latest stable `next` is **16.5.1** (published 2026-12-07; Node.js 20.9 or newer). Under the [support policy](https://nextjs.org/support-policy), Next.js 16 is Active LTS until the next major, and Next.js 15 is Maintenance LTS with security releases through 31 January 2027, so plan any 15 upgrade now. Versions 14 and earlier are unsupported.
- **Recent advisories.** The 14 October 2026 release (16.4.1 and 15.5.28) fixed two critical remote code execution flaws, one in `use cache` functions returning typed arrays and one in image optimization of SVG through `sharp`, and a high-severity denial of service against Server Actions; React published matching fixes the same day (19.3.1 and patch releases of 19.0 to 19.2). The 3 November release (16.4.5 and 15.5.29) fixed seven medium-severity issues, most of them cache isolation in Cache Components. Patch within the SLA in [vulnerability management](../../06-security/vulnerability-management.md), and treat React and `sharp` as part of the framework.
- **Naming.** Next.js 16 calls the request interception file `proxy.ts` (it was `middleware.ts`), and the documentation calls `"use server"` functions Server Functions (Server Actions when used as form actions).
- Next.js uses its own bundler (Turbopack by default in 16), not Vite; the [Vite guide](vite.md) does not apply. Choose Vite for client-only single-page apps and Next.js when you want its server rendering and routing.
- The tested example is [`examples/nextjs`](../../examples/nextjs/README.md): Next.js 16.5.1 with React 19.3.1, zod 4.6.7 and TypeScript 7.0.2, 105 test cases run against a production build here.

## Recommended architecture and structure

- Prefer the App Router. Default to **Server Components**; add `"use client"` at the smallest interactive leaf, such as a form. Client components cannot import modules marked `import "server-only"`, and the build fails if they try.
- Put authorization in a **data access layer** that every page, route handler, and Server Function calls, and make each of its functions check the session itself. Proxy and layouts are not enough: proxy checks can be skipped (CVE-2025-29927 let a header do it), and layouts do not re-run on every navigation. The data layer returns data transfer objects with only the fields the UI needs.
- Treat Route Handlers and Server Functions as public HTTP endpoints: authenticate, authorize, validate and rate-limit each one.
- Keep validation, redirect checks and formatting in framework-free modules so they can be unit-tested without Next.js.
- Process-wide state (an in-memory store, a limiter) may be loaded more than once, because proxy, instrumentation and route bundles are separate. Keep it in a database or a shared cache; for a single instance, hang it off `globalThis` under a private `Symbol.for` key, as the example does.

```text
app/                 routes: page.tsx, layout.tsx, error.tsx, not-found.tsx, route.ts, actions.ts
  projects/          ProjectForm.tsx ("use client"), actions.ts ("use server")
lib/                 framework-free: validation, safe redirects, formatting
lib/server/          data access layer and sessions, each file `import "server-only"`
proxy.ts             CSP nonce, optimistic redirects
instrumentation.ts   configuration check at start-up
next.config.ts       fixed headers, poweredByHeader: false
```

## Conventions and dependencies

- Pin `next`, `react`, `react-dom` and the type packages exactly, commit the lockfile, and install with `npm ci`. `next build` type-checks; run `tsc --noEmit` as well so tests are checked too. TypeScript 7.0.2 worked with Next.js 16.5.1 here.
- Validate every Server Function and route handler input with a schema (the example uses zod with `.strict()`, so unknown fields are errors, not silently dropped). Read only the fields you expect from `FormData`; Next.js adds its own `$ACTION_` fields when JavaScript is off.
- Use `<form action={serverFunction}>` with `useActionState` so forms work without JavaScript; return the submitted values in the state so the fields keep them after React resets the form. Use `useActionState`'s pending flag to disable the submit button.
- Pass the Server Function to the client form as a prop. The form can then be tested with a fake action.
- Call `revalidatePath` or `revalidateTag` after a mutation. Even when every page is dynamic, the client router cache keeps the previous payload for back and forward navigation; the example's test goes back after creating a project and fails without `revalidatePath`.
- Read and check environment variables once, in `instrumentation.ts` `register()`, and **exit** on failure: in 16.5.1 a throw there is logged, `next start` keeps listening, and every request gets a 500. The example's test starts the server without `APP_ORIGIN` and expects exit status 1.
- `next start` prints a telemetry notice; set `NEXT_TELEMETRY_DISABLED=1` in CI and production if your policy requires it.

## Security requirements

- **Content Security Policy.** Generate a nonce per request in `proxy.ts`, set the policy on the response, and set it on the request headers too, which is where the [CSP guide](https://nextjs.org/docs/app/guides/content-security-policy) says Next.js reads it. Next.js then adds the nonce to every script it renders. A nonce needs dynamic rendering, so pages with a nonce CSP cannot be static. Use `'strict-dynamic'` and no `'unsafe-inline'`; the example's test shows an injected `onerror` attribute blocked and reported. Put fixed headers (`nosniff`, `Referrer-Policy`, `Permissions-Policy`, HSTS, `Cross-Origin-Opener-Policy`) in `next.config` `headers()` and set `poweredByHeader: false`.
- **Sessions.** Use an opaque random ID in a `__Host-` cookie (`Secure`, `Path=/`, no `Domain`, `HttpOnly`, `SameSite=Lax`) and keep only its hash on the server, so sign-out revokes it. Delete the cookie with the same attributes: browsers ignore a `__Host-` cookie without `Secure`, so `cookies().delete(name)` left the old cookie in place in the example until it was replaced by `set(name, "", { ...options, maxAge: 0 })`.
- **CSRF.** Next.js compares `Origin` with the host for Server Functions; the example's test replays a captured call from another origin and it is refused. Route handlers get no such check: a cookie-authenticated `POST` handler must compare `Origin` with the configured application origin itself, and refuse a missing `Origin`.
- **Sign-in.** One message for an unknown user and a wrong password, a password hash computed even for unknown users, a per-username limit on failures that also refuses the right password while locked, and a redirect target checked on the server. Check redirect targets by parsing them with `new URL()` against a placeholder origin and comparing origins: that catches `//host` and `/\host` without hand-written rules.
- **Data exposure.** Only `NEXT_PUBLIC_` variables reach the browser; never prefix a secret. Props passed to Client Components are serialized into the page, so pass data transfer objects, not records.
- **Status codes and streaming.** A segment's `loading.tsx` starts a streamed 200 response before the page runs. After that, `redirect()` arrives as a `<meta http-equiv="refresh">` and `notFound()` as a page with status 200; the example's first version did exactly that. Check access before any loading boundary, then wrap only the slow part in `<Suspense>`.
- **Route handlers.** Check the media type (415), cap the body (413), parse JSON yourself (400), validate (422), and answer with problem details that are never cached.
- Configure `images.remotePatterns` narrowly and keep `sharp` patched if you use image optimization; review `dangerouslySetInnerHTML`, `next/script` and third-party tags.

## Testing strategy

- Unit-test framework-free modules with `node --test` (Node 22.18 runs TypeScript directly; import with the `.ts` extension and enable `allowImportingTsExtensions`).
- Test client components with Vitest, jsdom and Testing Library, passing a fake action: focus after errors, accessible descriptions, pending state, kept values, and axe.
- Run Playwright against `next build && next start`, not the development server: headers and nonces, each authorization boundary (another user's record, forged cookies, the `x-middleware-subrequest` header), Server Function and route handler CSRF, no-JavaScript form posts, keyboard use, and axe with WCAG 2.2 AA tags.
- Use `localhost`, not `127.0.0.1`, as the test origin: Chrome treats it as a secure context, so `Secure` and `__Host-` cookies work over HTTP in tests as they do over HTTPS.
- In Playwright request tests, send raw bodies as a `Buffer`: a string that is not valid JSON is JSON-encoded when the content type is JSON, which turns a malformed-body test into a validation test.
- Start the built server as a child process to test start-up failures.

## Performance considerations

- Stream with `<Suspense>` around slow data, below the access checks; start independent fetches in parallel.
- Keep client JavaScript small: server-first components and `"use client"` only on interactive leaves.
- Use `next/image` with `sizes`, `next/font`, and Core Web Vitals reporting; see [rendering and performance](../../03-frontend/rendering-and-performance.md).
- `/_next/static` assets are served `public, max-age=31536000, immutable` (checked by the example); personalized pages are `private, no-store`.

## Deployment standards

- Build once in CI with `next build`; run `next start` (or `output: "standalone"` with `node server.js`) in a container as a non-root user, or use a platform that supports the features you use.
- With more than one instance: a shared session and rate-limit store, a shared cache handler for ISR and `use cache`, and the same build ID and Server Function encryption key on every instance (`NEXT_SERVER_ACTIONS_ENCRYPTION_KEY`), per the [self-hosting guide](https://nextjs.org/docs/app/guides/self-hosting).
- Give the process its public origin (the example's `APP_ORIGIN`), checked at start-up.
- Health checks on a route that reads no session; error reporting with the error digest.
- Gate deploys on type check, tests, bundle budgets and `npm audit`.

## Frontend standards mapping

Apply [frontend security](../../03-frontend/frontend-security.md) (CSP, redirects, cookies), [forms and UI states](../../03-frontend/forms-and-ui-states.md) (error summary, focus, pending state), [accessibility and semantic HTML](../../03-frontend/accessibility-and-semantic-html.md), and [rendering and performance](../../03-frontend/rendering-and-performance.md). The [React guide](react.md) covers component rules that apply inside Next.js.

## Common anti-patterns

- Authorization only in `proxy.ts` or a layout; trusting hidden UI.
- Data layer functions that rely on their caller to have checked the session.
- `loading.tsx` above a page that redirects or returns not found.
- Cookie-authenticated route handlers without an `Origin` check.
- Throwing in `register()` and assuming the server stops.
- Deleting a `__Host-` cookie with `cookies().delete(name)`.
- Passing records or secrets to Client Components; `NEXT_PUBLIC_` secrets.
- `'unsafe-inline'` in `script-src`; static pages that are expected to carry a nonce.
- Testing against `next dev` only.

## Production readiness checklist

- [ ] Next.js 16 (or 15 until 31 January 2027) with matching React, pinned; advisories monitored; `npm audit` clean.
- [ ] Every page, route handler and Server Function goes through a data layer that checks the session; other users' records answer 404.
- [ ] Nonce CSP without `'unsafe-inline'`, fixed security headers, no `X-Powered-By`.
- [ ] `__Host-` session cookie, server-side revocation, sign-in rate limit, checked redirects.
- [ ] `Origin` checked in cookie-authenticated route handlers; media type, size and schema checks.
- [ ] Configuration checked at start-up with a non-zero exit.
- [ ] Forms work without JavaScript; Playwright and axe pass against a production build.
- [ ] Shared stores, cache handler and Server Function key when running more than one instance.

## Implementation examples

From [`examples/nextjs`](../../examples/nextjs/README.md). The data layer checks the session in every function and hides other users' records:

```ts
export async function findProject(id: string): Promise<ProjectDto | null> {
  const user = await requireUser(); // throws UnauthenticatedError
  if (!UUID.test(id)) return null;
  const project = state().projects.get(id);
  return project !== undefined && project.ownerId === user.id ? toDto(project) : null;
}
```

The Server Function validates, lets the data layer check again, and revalidates:

```ts
"use server";
export async function createProjectAction(_previous: ProjectFormState, formData: FormData): Promise<ProjectFormState> {
  if ((await currentUser()) === null) redirect("/signin?next=/projects");
  const values = { name: text(formData.get("name"), 200), budget: text(formData.get("budget"), 40) };
  const parsed = parseProject(formFields(formData));
  if (!parsed.ok) return { errors: parsed.errors, values };
  const { id } = await createProject(parsed.data); // RateLimitedError is returned as a message
  revalidatePath("/projects");
  redirect(`/projects/${id}`);
}
```

The route handler's CSRF check:

```ts
if (request.headers.get("origin") !== loadConfig().appOrigin) return problem(403, "Cross-site request refused");
```

## References

- [Next.js documentation](https://nextjs.org/docs) (checked 2026-12-08)
- [Next.js support policy](https://nextjs.org/support-policy)
- [Next.js security update, 14 October 2026](https://nextjs.org/blog/nextjs-security-update-october-14-2026)
- [Netlify summary of the November 2026 Next.js advisories](https://www.netlify.com/changelog/2026-11-03-nextjs-security-vulnerabilities/)
- [Next.js: Data security](https://nextjs.org/docs/app/guides/data-security)
- [Next.js: Content Security Policy](https://nextjs.org/docs/app/guides/content-security-policy)
- [Next.js: Self-hosting](https://nextjs.org/docs/app/guides/self-hosting)
- [CVE-2025-29927 advisory](https://github.com/advisories/GHSA-f82v-jwr5-mffw)
- npm registry data for `next` (16.5.1, published 2026-12-07), read 2026-12-08
- [Next.js example](../../examples/nextjs/README.md)

## Last reviewed

2026-12-08. Versions checked on that date; the example ran with Next.js 16.5.1, React 19.3.1 and Node.js 22.23.5. Review again when Next.js 17 ships and before Next.js 15's security support ends on 31 January 2027.
