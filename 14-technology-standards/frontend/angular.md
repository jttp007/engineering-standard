---
id: technology.frontend.angular
status: draft
owner: Frontend Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Angular

## Version context

- On 2026-12-07 the latest stable `@angular/core` is **22.3.2** (npm `latest`, published 2026-12-01; Node.js `^22.22.3 || ^24.15.0 || >=26.0.0`). Angular releases a major roughly every six months. Per the official policy each major gets 12 months of active support and 12 months of long-term support. Angular 22 (released 2026-06-03) is active until 2027-06; Angular 21 is in LTS until 2027-06. Versions 20 and earlier are unsupported.
- Upgrade one major at a time with `ng update` and the official update guide. Plan for at least one upgrade every 12 months.
- Modern Angular is standalone-first (NgModules are optional), signal-based (`signal`, `computed`, `effect`, signal inputs and queries, resource APIs), and uses built-in control flow (`@if`, `@for`, `@switch`) and the esbuild/Vite-based `@angular/build` application builder. Confirm the status of any API you rely on (stable, developer preview) in the release notes.
- This repository does not yet include an Angular application. Cross-framework patterns are proven in [frontend examples](../../examples/frontend-a11y/README.md).

## Recommended architecture

- Standalone components, directives, and pipes; route-level lazy loading with `loadComponent` and `loadChildren`.
- Organize by feature with a shared UI layer ([component architecture](../../03-frontend/component-architecture-and-design-systems.md)). Use `ChangeDetectionStrategy.OnPush` for components, and signals for local and derived state.
- Use services with `inject()` for shared logic and HttpClient; keep server state in a resource/cache layer and shared state in a signal store (or NgRx SignalStore/NgRx when the complexity warrants); follow [state management](../../03-frontend/state-management-and-data-fetching.md).
- Use typed reactive forms for non-trivial forms; follow [forms and UI states](../../03-frontend/forms-and-ui-states.md) for error summaries, focus management, and pending state.
- Use functional route guards and resolvers for navigation, but never as the only authorization control.
- Consider SSR/hydration (`@angular/ssr`) when SEO or first-load performance requires it, with incremental hydration where available.

## Project structure

```text
src/app/
  app.config.ts, app.routes.ts
  features/<name>/   components, services, routes, tests
  shared/            ui primitives, pipes, directives
  core/              interceptors, guards, auth, error handling
```

## Coding conventions

- Enable TypeScript `strict` and Angular's strict templates; use the official Angular ESLint rules, including template accessibility rules.
- Use signal inputs (`input()`), outputs (`output()`), and `model()`; avoid manual subscriptions: use `async` pipe, `toSignal`, `takeUntilDestroyed`, or `resource`.
- Use `@for` with a `track` expression using a stable ID.
- Follow the official style guide for naming and file layout; keep components presentational where possible.
- Move focus and announce route changes (use `LiveAnnouncer` and the router's title strategy); follow [accessibility](../../03-frontend/accessibility-and-semantic-html.md) and use `@angular/cdk/a11y` utilities for focus traps and announcements.

## Dependency management

- Commit the lockfile; use `npm ci`; keep all `@angular/*` packages and `typescript`/`zone.js`/`rxjs` on compatible versions; use `ng update` rather than manual bumps.
- Prefer the official Angular packages (Router, Forms, CDK, Material) and verify third-party libraries support your Angular major before upgrading.

## Security requirements

- Angular sanitizes template bindings by default. Avoid `bypassSecurityTrustHtml`, `bypassSecurityTrustScript`, `bypassSecurityTrustUrl`, and `bypassSecurityTrustResourceUrl` with untrusted data; each use needs review and a test. Do not build templates from user input and do not compile templates at runtime.
- Use Angular's HttpClient XSRF support (`withXsrfConfiguration`) for cookie-authenticated APIs and configure the server to validate the token; see [frontend security](../../03-frontend/frontend-security.md).
- Set a strict CSP; Angular supports nonce-based CSP via `ngCspNonce` and inlined critical CSS handling; avoid `'unsafe-inline'` for scripts.
- Keep tokens out of web storage; use HttpOnly cookies or a backend for frontend. Use interceptors to attach credentials only to your own API origins.
- Environment files and build-time constants ship to the browser; never include secrets.
- Guards and hidden menu items are not authorization; enforce on the server.

## Testing strategy

- Unit and component tests with the project's configured runner (Karma/Jasmine historically; check the current default for your version, and Vitest or Jest if adopted) using `TestBed` and component harnesses (`@angular/cdk/testing`). Query by role and label.
- Run `axe-core` in component tests and Playwright with `@axe-core/playwright` for end-to-end keyboard, focus, and contrast checks across Chromium, Firefox, and WebKit.
- Test guards, interceptors, resolvers, and error handling; use `HttpTestingController` for the network boundary; test cancellation and out-of-order responses.

## Performance considerations

- Use `OnPush`, signals, `@for` `track`, and `@defer` blocks to load heavy UI lazily; lazy-load routes; use `NgOptimizedImage` with dimensions and `priority` for the LCP image.
- Enable the production build, bundle budgets in `angular.json`, and a bundle analyzer; remove unused modules and polyfills according to your [support policy](../../03-frontend/responsive-design-and-browser-compatibility.md).
- Consider zoneless change detection where your version marks it stable, and test thoroughly when enabling it.
- Meet the budgets in [rendering and performance](../../03-frontend/rendering-and-performance.md).

## Deployment standards

- `ng build` (production configuration) produces fingerprinted output; serve with immutable caching and HTML revalidation, and configure history fallback for client routing. SSR deployments run the Node server with health checks and a CDN.
- Set security headers and CSP at the server or CDN; configure source maps for the error tracker.
- Gate deploys on type check, lint, unit, end-to-end, budgets, and `npm audit`; keep rollback artifacts.

## Common anti-patterns

- Bypassing the sanitizer to make something render.
- Manual subscriptions without teardown; nested subscribes; mutating inputs.
- Default change detection everywhere with heavy templates; function calls in templates that do real work.
- Giant shared modules or services with unrelated state.
- Putting authorization only in guards; tokens in `localStorage`.
- Skipping `ng update` and falling behind the support window.

## Production readiness checklist

- [ ] Running a supported Angular major with a dated upgrade plan.
- [ ] Strict TypeScript and templates; lint and accessibility rules enforced.
- [ ] No unreviewed `bypassSecurityTrust*`; XSRF and CSP configured; no secrets in environment files.
- [ ] Route changes announce and manage focus; loading, empty, and error states covered.
- [ ] Cross-browser end-to-end and axe checks pass; budgets enforced in `angular.json`.
- [ ] Error reporting and rollback in place.

## Implementation examples

```ts
@Component({
  selector: "app-item-list",
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (items.isLoading()) { <p role="status">Loading items…</p> }
    @else if (items.error()) { <p role="alert">Items could not be loaded. <button type="button" (click)="items.reload()">Try again</button></p> }
    @else {
      @for (item of items.value() ?? []; track item.id) { <li>{{ item.name }}</li> }
      @empty { <p>No items yet.</p> }
    }
  `,
})
export class ItemListComponent {
  items = httpResource<Item[]>(() => "/api/items");
}
```

Check the exact resource API status for your Angular version before use. The snippet shows the loading, error, empty, and success states required by [forms and UI states](../../03-frontend/forms-and-ui-states.md); it has not been executed in an Angular test run in this repository.

## References

- [Angular documentation](https://angular.dev); checked 2026-12-07.
- [Angular releases and support policy](https://angular.dev/reference/releases).
- [Angular security](https://angular.dev/best-practices/security).
- [Angular accessibility](https://angular.dev/best-practices/a11y).
- [Angular update guide](https://angular.dev/update-guide).
- [Angular style guide](https://angular.dev/style-guide).
- npm registry data for `@angular/core` (latest 22.3.2), read 2026-12-07.

## Last reviewed

2026-12-07
