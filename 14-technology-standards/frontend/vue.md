---
id: technology.frontend.vue
status: draft
owner: Frontend Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Vue

## Version context

- On 2026-12-07 the latest stable `vue` is **3.5.47** (npm `latest`, published 2026-12-03). A 3.6 line is in release-candidate status (`rc`, 3.6.0-rc.18) and adds the opt-in Vapor rendering mode; do not adopt release candidates in production without a recorded decision.
- Vue 2 reached end of life on 2023-12-31; migrate remaining Vue 2 applications.
- Use the Composition API with `<script setup>` and TypeScript for new code. The Options API remains supported for existing code.
- Typical stack: [Vite](vite.md) for builds (Vue's official tooling), Vue Router, Pinia for shared state, Vitest and Vue Test Utils for tests, Nuxt when server rendering or file-based routing is wanted. Check each tool's support for your Vue version and Node.js version.
- This repository does not yet include a Vue application. The cross-framework patterns (forms, security headers, CSP, redirect guard, accessibility checks) are proven in [frontend examples](../../examples/frontend-a11y/README.md) with React and plain HTML.

## Recommended architecture

- Single-file components, small and focused; extract reusable logic into composables (`useXxx`) that return refs and functions, with clear inputs and cleanup.
- Organize by feature with a shared design-system layer ([component architecture](../../03-frontend/component-architecture-and-design-systems.md)).
- Keep server data in a cache layer (Nuxt `useAsyncData`/`useFetch`, TanStack Vue Query, or Pinia Colada) and keep Pinia for genuinely shared client state; follow [state management](../../03-frontend/state-management-and-data-fetching.md).
- Use props down, events up (`defineEmits`), and `v-model` via `defineModel`; avoid mutating props and avoid deep `provide`/`inject` for general state.
- Model async views with loading, empty, error, and success states; use `<Suspense>` only after understanding its status in your version.

## Project structure

```text
src/
  main.ts, App.vue
  router/            route definitions with lazy imports
  features/<name>/   components, composables, api, tests
  components/        design-system primitives
  stores/            Pinia stores (shared state only)
  lib/               framework-free utilities
```

## Coding conventions

- Enable `eslint-plugin-vue` with the recommended (or strongly recommended) preset, `vue-tsc` for type checking, and TypeScript strict mode.
- Use `ref` for values and `reactive` carefully; do not destructure reactive objects without `toRefs`. Use `computed` for derived state and `watch` only for side effects, with cleanup.
- Always use `:key` with `v-for` using stable IDs; never combine `v-if` and `v-for` on one element.
- Use semantic elements and labels; use `useId()` (Vue 3.5) to link labels and descriptions; follow [accessibility](../../03-frontend/accessibility-and-semantic-html.md) and [forms](../../03-frontend/forms-and-ui-states.md), including error summaries and focus management after route changes (announce route changes and move focus to the main heading).
- Name multi-word components to avoid clashing with HTML elements.

## Dependency management

- Commit the lockfile; install with `npm ci`; pin exact versions for `vue`, `vue-router`, `pinia`, and the build tool, and keep the `vue` and compiler versions aligned.
- Prefer a small set of maintained libraries with Vue 3 support; review size with a bundle analyzer.

## Security requirements

- Mustache interpolation and `:attr` bindings are escaped. `v-html` renders raw HTML: forbid it unless the content is sanitized (DOMPurify with an allow-list) and reviewed.
- Never compile user-provided templates at runtime (equivalent to executing arbitrary code). Do not use `eval`-like APIs.
- Validate URLs used in `:href`/`:src` and redirects, as in [frontend security](../../03-frontend/frontend-security.md). Vue does not sanitize `javascript:` URLs bound to `href`.
- Only `VITE_`-prefixed env variables reach the browser: never put secrets there.
- Set a CSP without `'unsafe-inline'` for scripts; use the CSP-compatible runtime build when templates are precompiled, and avoid the runtime compiler build in production.
- Nuxt server routes and middleware are public endpoints: validate input, authorize on the server, and keep Nuxt patched.

## Testing strategy

- Vitest with Vue Test Utils and Testing Library for Vue, querying by role and label. Add `axe-core` checks to component tests.
- Playwright with `@axe-core/playwright` in Chromium, Firefox, and WebKit for keyboard, focus, reflow, and contrast.
- Test composables in isolation, Pinia stores with `createTestingPinia`, and router guards with a real router instance.
- Cover loading, error, empty, and success states, cancellation, and out-of-order responses.

## Performance considerations

- Lazy-load routes (`() => import(...)`) and heavy components (`defineAsyncComponent`); use `v-once`/`v-memo` only after profiling.
- Prefer `shallowRef` for large immutable data; avoid making huge objects deeply reactive; virtualize long lists.
- Keep render functions cheap; avoid watchers that trigger cascades.
- Follow the budgets in [rendering and performance](../../03-frontend/rendering-and-performance.md); use Nuxt rendering modes (static, hybrid, SSR) deliberately and avoid hydration mismatches.

## Deployment standards

- `vite build` produces fingerprinted assets; serve them immutably and serve HTML with revalidation. For SPAs, configure history-mode fallback to `index.html` without hiding 404s for assets or API paths.
- Set security headers and CSP at the server or CDN. For Nuxt SSR, deploy with a supported Nitro preset and a shared cache for multi-instance setups.
- Gate deploys on `vue-tsc`, lint, unit and end-to-end tests, bundle budgets, and audit; keep rollback builds.

## Common anti-patterns

- `v-html` with user data; runtime template compilation of user input.
- Mutating props; relying on deep watchers for derived state.
- Index keys on dynamic lists; `v-if` with `v-for` together.
- Putting all state in a global Pinia store; fetching data in many components without a cache.
- Losing reactivity by destructuring `reactive` objects.
- Clickable `div`s, missing labels, no focus management on route change in SPAs.

## Production readiness checklist

- [ ] Vue and tooling versions pinned; no Vue 2 or release candidates in production without decision.
- [ ] Lint, `vue-tsc`, and accessibility checks enforced in CI.
- [ ] No unreviewed `v-html`; user URLs and redirects validated.
- [ ] Secrets absent from the bundle; CSP enforced.
- [ ] Route changes announce and manage focus; states for loading, empty, error covered.
- [ ] Cross-browser end-to-end and axe checks pass; bundle budgets enforced.
- [ ] Error reporting and rollback in place.

## Implementation examples

```vue
<script setup lang="ts">
import { ref, computed, useId } from "vue";
const email = ref("");
const touched = ref(false);
const id = useId();
const error = computed(() => (touched.value && !/^\S+@\S+\.\S+$/.test(email.value) ? "Enter an email like name@example.com." : ""));
</script>

<template>
  <label :for="`${id}-email`">Email address</label>
  <input :id="`${id}-email`" v-model="email" type="email" autocomplete="email"
         :aria-invalid="error ? 'true' : undefined" :aria-describedby="error ? `${id}-err` : undefined"
         @blur="touched = true">
  <p v-if="error" :id="`${id}-err`">{{ error }}</p>
</template>
```

This snippet follows the label, description, and invalid-state pattern tested in the [frontend examples](../../examples/frontend-a11y/README.md) but has not been executed in a Vue test run in this repository.

## References

- [Vue documentation](https://vuejs.org/guide/introduction.html); checked 2026-12-07.
- [Vue: Security](https://vuejs.org/guide/best-practices/security.html).
- [Vue: Accessibility](https://vuejs.org/guide/best-practices/accessibility.html).
- [Vue: Performance](https://vuejs.org/guide/best-practices/performance.html).
- [Vue style guide](https://vuejs.org/style-guide/).
- [Vue 2 end of life](https://v2.vuejs.org/lts/).
- npm registry data for `vue` (latest 3.5.47; rc 3.6.0-rc.18), read 2026-12-07.

## Last reviewed

2026-12-07
