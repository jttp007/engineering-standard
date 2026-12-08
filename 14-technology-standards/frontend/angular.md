---
id: technology.frontend.angular
status: draft
owner: Frontend Standards Maintainer
last_reviewed: 2026-12-08
next_review: 2027-06-08
---
# Angular

## Version context

Checked 2026-12-08:

- **Releases.** The latest stable `@angular/core` is **22.3.2** (`@angular/cli` and `@angular/build` 22.3.0). Node.js `^22.22.3 || ^24.15.0 || >=26.0.0`; TypeScript `>=6.0 <6.1` only, so TypeScript 7 is refused.
- **Support.** From version 22 Angular ships one major release a year (the cycle was six months before), and each major gets 12 months of active support and 12 months of long-term support. Angular 22 (released 2026-06-03) is active until 2027-06 and in LTS until 2028-06; Angular 21 is in LTS until 2027-06; 20 and earlier are unsupported. Version 23 is planned for about June 2027.
- **Advisories.** 2026 brought many advisories, most of them in server-side rendering (`@angular/platform-server`, `@angular/ssr`, `HttpTransferCache` in `@angular/common`) and in sanitizer or i18n handling in the compiler. For 22.x the latest fixes on 2026-12-08 are in 22.1.7 (`@angular/ssr`) and 22.2.1 (`@angular/router` and `@angular/platform-server`); for 21.x in 21.2.25. Run 22.3.2 or later and gate builds on `npm audit`.
- **What 22 changed.** `OnPush` is the default change detection (the old default is now `Eager`), `strictTemplates` is on by default, `HttpClient` uses `fetch` by default, and Signal Forms and the resource APIs (`resource`, `rxResource`, `httpResource`) are stable. New applications are zoneless.
- **Upgrades.** One major at a time with `ng update` and the official update guide.
- The tested example is [`examples/angular`](../../examples/angular/README.md): a zoneless single-page app on Angular 22.3.2 with Vitest component tests, build and host tests, and browser tests under a CSP with Trusted Types.

## Recommended architecture and structure

- Standalone components, lazy-loaded routes with `loadComponent`, signals for state, and built-in control flow (`@if`, `@for` with `track`, `@switch`).
- Put every call to the server in one module: `httpResource` for reads (it cancels the previous request when its inputs change and when the component is destroyed) and a service for writes, with a `timeout` on every request, a Zod `parse` on every response, and failures turned into a few error kinds the UI can show. Resources must be created in an injection context, so expose them as functions that components call in a field initialiser.
- Give data views explicit states (loading, error with `reload()`, empty, success).
- Bind route parameters to inputs with `withComponentInputBinding()`.
- Route guards decide what to show, not what a user may do: the API checks every request.
- Shared state in services with signals; NgRx SignalStore only when the complexity warrants it ([state management](../../03-frontend/state-management-and-data-fetching.md)).

```text
src/app/
  api.ts                 the only module that knows the API
  app.config.ts          HttpClient (XSRF names), router
  app.routes.ts          lazy routes with titles and a catch-all
  app.ts                 skip link, focus after navigation
  pages/                 one component per route
  validation.ts          rules shared with the server
server.ts                the host: CSP, Trusted Types, caching, fallback
```

## Conventions and dependencies

- Pin every `@angular/*` package, TypeScript 6.0 and the lockfile; use `npm ci` and `ng update`.
- Type-check templates: `ngc -p tsconfig.app.json --noEmit` checks templates with `strictTemplates` (plain `tsc` does not), and `extendedDiagnostics` can be raised to errors.
- Unit tests run through `ng test` with the Vitest runner (`@angular/build:unit-test`); set `include` so other `*.test.ts` files are not picked up.
- **Signal Forms.** `form(model, schema)` with `validate()` rules from the shared validation module; `[formField]` on each input; `submit(form, { action })`, where the action returns server errors with a `fieldTree` so they show on the fields; `submitting()` for the pending state (and `submit()` already ignores a second call while one runs). Signal Forms set no ARIA attributes: bind `aria-invalid` and `aria-describedby` yourself, show a field's error once it is touched, and show an error summary that takes focus after a failed submission.
- **Navigation.** Give each route a `title`; after each client-side navigation move focus to `<main>`, but not on the first navigation (the page load), so the skip link stays the first stop. With `<base href="/">`, `href="#id"` leaves the route: skip links and summary links must move focus themselves.
- **Zod.** Call `z.config({ jitless: true })` once when the CSP has no `'unsafe-eval'` or Trusted Types are enforced; otherwise Zod's `new Function("")` probe is reported as a violation.

## Security requirements

- **Sanitizer.** Angular sanitizes `[innerHTML]`, URL and style bindings. Its HTML allow-list is broad: the example's tests show `<script>`, event handlers, `style`, `iframe`, `form` and `svg` removed and `javascript:` links prefixed with `unsafe:`, but `class`, `data:` links and `<img>` with a remote `src` kept. Use the CSP's `img-src` to stop remote images, or sanitize with a narrower allow-list first. Chrome reports inline-handler violations while the sanitizer parses such markup, although nothing runs.
- **Bypass calls.** No `bypassSecurityTrust*` with data from outside. Each use needs a review and a test. With Trusted Types enforced and `angular#unsafe-bypass` left out of the policy, a bypass fails visibly: in the example the notes stopped rendering.
- **CSP and Trusted Types.** For a static build, send `script-src 'self'; style-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; require-trusted-types-for 'script'; trusted-types angular angular#bundler` from the host. Turn off critical CSS inlining (`optimization.styles.inlineCritical: false`): it adds an inline `<style>` and an inline `<script>` that the CSP blocks, which leaves the stylesheet on `media="print"`. Angular's alternatives are `security.autoCsp` (hashes, scripts only, not with SSR) or a per-request nonce with `ngCspNonce`.
- **XSRF.** `HttpClient` reads the `XSRF-TOKEN` cookie and sends `X-XSRF-TOKEN` on state-changing requests to relative or same-origin URLs only. The example's tests show it is not sent on GET, to an absolute cross-origin URL or to a protocol-relative URL (which leaked the token before 21.0.1 and 20.3.14). The server must set the cookie and check the header; name both in `withXsrfConfiguration` so a mismatch shows in review.
- **Ahead-of-time compilation only.** Do not ship `@angular/compiler`: the JIT compiler needs `'unsafe-eval'` and adds about 500 kB. A bundle budget catches it.
- **Server-side rendering.** If you use SSR, set `security.allowedHosts`, keep `trustProxyHeaders` off unless a proxy sets those headers, and keep `@angular/ssr` and `@angular/platform-server` on the latest patch; most 2026 advisories are there.
- Environment files and build-time constants ship to the browser; no secrets. Keep tokens out of web storage.

## Testing strategy

- `ng test` with Vitest and jsdom: `TestBed` with `provideHttpClientTesting()` and `HttpTestingController`, including `cancelled` for cancellation; `TestBed.tick()` to run change detection without zone.js (do not await `whenStable()` while a request is open: it waits for it); axe-core on rendered forms.
- `node --test` for the build output (source maps, hashed names, no inline code, no JIT compiler or `eval`, the initial size) and for the host (headers, caching, fallback, path traversal).
- Playwright against the production build behind the host with the real CSP, answering `/api` with `page.route`: violations collected from `securitypolicyviolation`, cancellation on leaving (`net::ERR_ABORTED`), deadlines with `page.clock`, the XSRF header from a cookie set with `context.addCookies`, keyboard use, focus, sanitizer behaviour with and without the CSP, deep links, and axe with WCAG 2.2 AA tags.

## Performance considerations

- Lazy-load routes and use `@defer` for heavy parts of a page; keep `OnPush` (the default) and signals.
- Set bundle budgets in `angular.json`. The example's initial script is 276 kB before compression (75 kB compressed); Zod is the largest lazy chunk (429 kB, 78 kB compressed), so consider `zod/mini` when size matters.
- `NgOptimizedImage` with dimensions and `priority` for the largest image; meet [rendering and performance](../../03-frontend/rendering-and-performance.md).

## Deployment standards

- `ng build` once in CI; serve `dist/browser` from a host or CDN that sends the CSP and security headers, caches hashed files as immutable (Angular's hashes can contain `-` and `_`), serves `index.html` with `no-cache` for client routes, and answers missing files with 404.
- Keep source maps out of the public output; upload them to the error tracker.
- Gate deploys on `ngc` template checks, unit, build-output, host and browser tests, budgets and `npm audit`.

## Frontend standards mapping

Apply [frontend security](../../03-frontend/frontend-security.md), [forms and UI states](../../03-frontend/forms-and-ui-states.md), [accessibility and semantic HTML](../../03-frontend/accessibility-and-semantic-html.md), and [state management and data fetching](../../03-frontend/state-management-and-data-fetching.md).

## Common anti-patterns

- `bypassSecurityTrust*` to make content render, or `angular#unsafe-bypass` added to the policy to silence Trusted Types.
- Relying on the sanitizer alone for user-supplied HTML when remote images or `data:` links matter.
- Critical CSS inlining left on with a strict CSP, or `'unsafe-inline'` added to make it work.
- Shipping the JIT compiler; budgets switched off.
- Manual subscriptions without teardown; requests without a deadline, cancellation or response check.
- Guards as the only access control; tokens in `localStorage`.
- `href="#…"` links under `<base href="/">`; no focus or title change after navigation.
- Falling behind the support window: Angular 21 leaves LTS in June 2027.

## Production readiness checklist

- [ ] Angular 22.3.2 or later pinned with TypeScript 6.0; `npm audit` clean; an upgrade plan before 23.
- [ ] `ngc` template type checks, component, build-output and browser tests in CI.
- [ ] No `bypassSecurityTrust*` on outside data; Trusted Types enforced without `angular#unsafe-bypass`.
- [ ] Strict CSP from the host; critical CSS inlining off (or `autoCsp` or nonces); no JIT compiler; Zod `jitless` if Zod is used.
- [ ] XSRF cookie and header agreed with the server and checked there.
- [ ] Every request has a deadline and a schema check; resources cancel on leave.
- [ ] Titles and focus follow navigation; forms mark fields, focus an error summary and block double submission; axe passes.
- [ ] SSR (if used): allowed hosts set, proxy headers trusted only behind a proxy, latest patch.

## Implementation examples

From [`examples/angular`](../../examples/angular/README.md). A resource with a deadline and a schema check, created in the component's injection context:

```ts
export function projectResource(id: () => string): HttpResourceRef<Project | undefined> {
  const base = inject(API_BASE);
  const timeout = inject(API_TIMEOUT_MS);
  return httpResource(() => ({ url: `${base}/projects/${encodeURIComponent(id())}`, timeout }), {
    parse: (raw) => projectSchema.parse(raw),
  });
}
```

A Signal Forms submission that puts server errors on the fields:

```ts
const ok = await submit(this.projectForm, {
  action: async (fields) => {
    try {
      const project = await this.api.create(parsed.data);
      await this.router.navigate(["/projects", project.id]);
      return undefined;
    } catch (error) {
      const failure = toApiError(error);
      const errors = [];
      if (failure.fieldErrors.name !== undefined) errors.push({ kind: "server", message: failure.fieldErrors.name, fieldTree: fields.name });
      if (failure.fieldErrors.budget !== undefined) errors.push({ kind: "server", message: failure.fieldErrors.budget, fieldTree: fields.budget });
      if (errors.length === 0) this.status.set(failure.message);
      return errors;
    }
  },
});
```

## References

- [Angular documentation](https://angular.dev) (checked 2026-12-08)
- [Angular releases and support policy](https://angular.dev/reference/releases)
- [Angular security](https://angular.dev/best-practices/security)
- [Signal Forms: form submission](https://angular.dev/guide/forms/signals/form-submission)
- [Angular accessibility](https://angular.dev/best-practices/a11y)
- [Angular update guide](https://angular.dev/update-guide)
- [What's new in Angular 22.0](https://blog.ninja-squad.com/2026/06/03/what-is-new-angular-22.0) (Ninja Squad)
- npm registry data for `@angular/core` (22.3.2) and the npm advisory database for `@angular/*`, read 2026-12-08
- [Angular example](../../examples/angular/README.md)

## Last reviewed

2026-12-08. Versions checked on that date; the example ran with Angular 22.3.2, TypeScript 6.0.3, Vitest 5.1.2 and Node.js 22.23.5. Review again when Angular 23 is released or a new advisory affects 22.x.
