---
id: technology.frontend.vue
status: draft
owner: Frontend Standards Maintainer
last_reviewed: 2026-12-08
next_review: 2027-06-08
---
# Vue

## Version context

Checked 2026-12-08:

- **Releases.** The latest stable `vue` is **3.5.47** (published 2026-12-03). Vue 3.6 is a release candidate (`rc`, 3.6.0-rc.18) with the opt-in Vapor rendering mode; do not adopt it in production without a recorded decision. Vue 2 reached end of life on 31 December 2023.
- **Router.** `vue-router` **5.6.1** is the latest; 5.0.0 (29 January 2026) merged file-based routing from `unplugin-vue-router` into the router without breaking the 4.x API, per the [v4 to v5 migration guide](https://router.vuejs.org/guide/migration/v4-to-v5). 4.x stays on the `v4-latest` tag (4.6.5).
- **Tooling.** [Vite](vite.md) 8 with `@vitejs/plugin-vue` 6.1.1, Vitest 5 and Vue Test Utils 2.6.0 for tests, `vue-tsc` 3.4.1 for type checks. `vue-tsc` 3.4.1 does not run with TypeScript 7.0.2 (it cannot resolve `typescript/lib/tsc`, which TypeScript 7 does not export); the example pins TypeScript 6.0.3. Use Nuxt when you need server rendering.
- Use the Composition API with `<script setup lang="ts">` for new code.
- The tested example is [`examples/vue`](../../examples/vue/README.md): a single-page app on Vue 3.5.47 and Vue Router 5.6.1 with component, build-output and browser tests.

## Recommended architecture and structure

- Single-file components that stay small; logic shared between components goes into composables (`useXxx`) that return refs and functions and clean up after themselves (`onScopeDispose`).
- Put every call to the server in one API module that applies a deadline, accepts an `AbortSignal`, parses responses with a schema, and turns failures into a small set of error kinds the UI can show. Inject it with `provide`/`inject` so component tests can pass a fake.
- Give data views explicit states (loading, error with retry, empty, success) and cancel the request in flight when the user reloads or leaves; ignore answers that arrive late.
- Route guards, hidden links and disabled buttons are conveniences. Everything in the bundle runs on the user's machine, so the API checks every request itself.
- Pinia for state shared across routes; local state first, as in [state management](../../03-frontend/state-management-and-data-fetching.md).

```text
src/
  api.ts               the only module that calls the server
  composables/         useAsync and friends
  components/          ProjectForm.vue, SafeHtml.vue (the only v-html)
  pages/               one component per route
  router.ts, App.vue   routes, titles, focus after navigation
```

## Conventions and dependencies

- Pin `vue`, `vue-router`, the Vite plugin, `vue-tsc` and TypeScript; commit the lockfile; run `vue-tsc --noEmit` in CI.
- When `npm audit` flags a development-only transitive dependency, prefer an `overrides` entry to a patched release that the parent only uses in code you do not run, and record why. On 2026-12-08 Vue Test Utils 2.6.0 pulled in `glob` and `minimatch` releases with moderate advisories through `js-beautify`; the example overrides `glob` and `editorconfig` and says when to remove the override.
- Use `useId()` for label, error and summary IDs. Use `v-model` with a single `reactive` object per form, validate with the same schema the server uses for fast feedback, and treat the server's answer as final.
- Guard submit handlers against a second submission while one is in flight and disable the button; show server field errors in the same summary as local ones and move focus to it.
- Single-page navigation is silent for screen readers: set `document.title` in `router.afterEach` and move focus to `<main>` after each client-side navigation, but not on the first load.

## Security requirements

- **`v-html`.** Vue escapes text interpolation, but `v-html` inserts markup as is. Allow it in one component that sanitizes with DOMPurify and an allow-list of tags, attributes and URL schemes. The example's tests show `onerror`, `javascript:` and `data:` URLs, `style`, `iframe`, `svg` and `form` removed. With the CSP switched off the injected handlers still do not run, so the sanitizer, not the CSP, is what protects the page. With a strict CSP, Chrome still reports an inline event handler violation while DOMPurify parses such markup, although nothing runs; expect these reports in CSP monitoring.
- **Bundle contents.** Only `VITE_`-prefixed variables reach the bundle, and everything in them is public. The example's build test sets an unprefixed secret and checks it is absent; widening `envPrefix` would ship it.
- **CSP.** Use the runtime-only build (the default with `@vitejs/plugin-vue`): templates are compiled at build time, so the bundle has no `new Function` and needs no `'unsafe-eval'`. The full build (`vue/dist/vue.esm-bundler.js`) carries the template compiler. Vite's `index.html` has no inline script, so `script-src 'self'` and `style-src 'self'` work; the example serves that policy from `vite preview` and its browser tests see no violations in normal use.
- **API calls.** `credentials: "same-origin"`, a deadline on every request, path segments encoded with `encodeURIComponent`, and responses checked against a schema before use.
- **Source maps** stay out of the public build (`build.sourcemap: false`); upload them to the error tracker.
- Validate URLs placed in `href`, `src` or `:to` from user data; avoid `javascript:` URLs.

## Testing strategy

- Vitest with jsdom and Vue Test Utils: mount components with `attachTo: document.body` to check focus; provide a fake API; use `effectScope` to test composables, including cancellation and late answers.
- `node --test` for the build output: environment variables, source maps, hashed names, no inline code, no `new Function`.
- Playwright against `vite build` and `vite preview` with the production CSP, answering `/api` requests with `page.route`: loading, error and retry, empty, cancellation on leaving (`net::ERR_ABORTED`), keyboard use, focus after navigation, sanitizer behaviour, deep links, and axe with WCAG 2.2 AA tags.

## Performance considerations

- Split routes with dynamic `import()` in route definitions once the bundle grows; the example's bundle is about 219 kB before compression, most of it Zod and DOMPurify.
- `v-memo`, `shallowRef` and `markRaw` only where profiling shows a cost.
- Serve hashed assets as immutable and `index.html` with revalidation.

## Deployment standards

- Build once in CI; serve `dist/` from a static host or CDN that sends the CSP and security headers and falls back to `index.html` for client-side routes.
- Gate deploys on `vue-tsc`, unit, build-output and browser tests, bundle budgets and `npm audit`.

## Frontend standards mapping

Apply [frontend security](../../03-frontend/frontend-security.md), [forms and UI states](../../03-frontend/forms-and-ui-states.md), [accessibility and semantic HTML](../../03-frontend/accessibility-and-semantic-html.md), and [state management and data fetching](../../03-frontend/state-management-and-data-fetching.md).

## Common anti-patterns

- `v-html` with unsanitized input, or in more than one place.
- Route guards as the only access control.
- Secrets in `VITE_` variables, or a widened `envPrefix`.
- The full Vue build in production, which needs `'unsafe-eval'`.
- `fetch` calls in components without a deadline, cancellation or response check.
- Data views without loading, error and empty states; no focus or title change after navigation.

## Production readiness checklist

- [ ] Vue 3.5 and Vue Router 5 pinned; no release candidates in production without a decision; `npm audit` clean.
- [ ] `vue-tsc`, component, build-output and browser tests in CI.
- [ ] One sanitizing component for `v-html`, with tests for hostile markup.
- [ ] No secrets in the bundle; no source maps in the public output.
- [ ] Strict CSP from the host; runtime-only build.
- [ ] Every request has a deadline and is cancelled on leave; responses are schema-checked.
- [ ] Titles and focus follow navigation; forms focus an error summary; axe passes.

## Implementation examples

From [`examples/vue`](../../examples/vue/README.md). The composable that keeps one request in flight:

```ts
export function useAsync<T>(load: (signal: AbortSignal) => Promise<T>) {
  const state = shallowRef<AsyncState<T>>({ status: "loading" });
  let controller: AbortController | undefined;

  async function reload() {
    controller?.abort();
    const current = new AbortController();
    controller = current;
    state.value = { status: "loading" };
    try {
      const data = await load(current.signal);
      if (controller === current) state.value = { status: "success", data };
    } catch (error) {
      if (controller !== current || current.signal.aborted) return;
      state.value = { status: "error", message: error instanceof ApiError ? error.message : "Something went wrong." };
    }
  }

  onScopeDispose(() => controller?.abort());
  void reload();
  return { state, reload };
}
```

The only place markup from outside becomes HTML:

```ts
const ALLOWED_TAGS = ["p", "br", "strong", "em", "ul", "ol", "li", "a", "code"];
export function sanitizeHtml(html: string): string {
  return DOMPurify.sanitize(html, { ALLOWED_TAGS, ALLOWED_ATTR: ["href"], ALLOWED_URI_REGEXP: /^(?:https?:|mailto:|\/)/i });
}
```

## References

- [Vue documentation](https://vuejs.org/guide/introduction.html) (checked 2026-12-08)
- [Vue: Security](https://vuejs.org/guide/best-practices/security.html)
- [Vue: Accessibility](https://vuejs.org/guide/best-practices/accessibility.html)
- [Vue Router: migrating from v4 to v5](https://router.vuejs.org/guide/migration/v4-to-v5)
- [Vue 2 end of life](https://v2.vuejs.org/lts/)
- npm registry data for `vue` (3.5.47) and `vue-router` (5.6.1), read 2026-12-08
- [Vue example](../../examples/vue/README.md)

## Last reviewed

2026-12-08. Versions checked on that date; the example ran with Vue 3.5.47, Vue Router 5.6.1, Vite 8.4.2 and Node.js 22.23.5. Review again when Vue 3.6 is released.
