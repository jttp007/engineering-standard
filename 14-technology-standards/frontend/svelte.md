---
id: technology.frontend.svelte
status: draft
owner: Frontend Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Svelte and SvelteKit

## Version context

- On 2026-12-07 the latest stable `svelte` is **5.60.2** (npm `latest`, published 2026-12-04) and the latest stable `@sveltejs/kit` is **3.5.0** (published 2026-12-04; requires Node.js 22.17 or newer). SvelteKit 2.x remains published on the `version-2` tag (2.70.4). Check the SvelteKit migration guide before moving from 2 to 3.
- Svelte 5 uses **runes** (`$state`, `$derived`, `$effect`, `$props`, `$bindable`) and snippets. Svelte 4 patterns (`export let`, `$:`, stores for local state) are legacy; new code should use runes.
- Svelte has no published long-term-support schedule that this page verified; plan on staying within the latest major and review releases at least every 6 months.
- This repository does not yet include a Svelte application. Cross-framework patterns (progressive enhancement, forms, CSP, redirect guard, accessibility checks) are proven in [frontend examples](../../examples/frontend-a11y/README.md).

## Recommended architecture

- Use SvelteKit for applications: file-based routing, server `load` functions, form actions, hooks, and adapters for deployment targets. Use plain Svelte with [Vite](vite.md) only for embedded widgets. SvelteKit is built on Vite, so the Vite environment-variable, dev-server, and build-output rules apply to it.
- Server-first data: load data in `+page.server.ts` (or `+layout.server.ts`) for anything that needs secrets or authorization; use universal `load` only for public data.
- Use **form actions** with `use:enhance` for mutations so forms work without JavaScript and enhance progressively; follow [forms and UI states](../../03-frontend/forms-and-ui-states.md).
- Keep component state local with runes; share state through context or small `.svelte.ts` modules (avoid module-level state on the server, which is shared across requests and can leak user data).
- Choose per-route rendering (prerender, SSR, or client only) deliberately and record it ([rendering and performance](../../03-frontend/rendering-and-performance.md)).
- Handle errors with `+error.svelte` and the `handleError` hook; add loading, empty, and error states to each data view.

## Project structure

```text
src/
  routes/            +page.svelte, +page.server.ts, +layout.svelte, +error.svelte
  lib/               components, utilities, server-only code (lib/server)
  hooks.server.ts    security headers, auth, error handling
svelte.config.js     adapter, csp, alias
```

Place server-only code under `src/lib/server`; SvelteKit refuses to bundle it into client code.

## Coding conventions

- Use TypeScript, `svelte-check`, and `eslint-plugin-svelte` (which includes accessibility checks) in CI; Svelte's compiler also emits accessibility warnings: treat them as errors.
- Prefer `$derived` for computed values and avoid `$effect` for state synchronization; use `$effect` only for external side effects with cleanup.
- Use keyed `{#each items as item (item.id)}` blocks with stable IDs.
- Use semantic elements, labels, and `aria-*` attributes as in [accessibility](../../03-frontend/accessibility-and-semantic-html.md); manage focus after navigation (SvelteKit resets focus to the body or `autofocus` element after navigation; verify it matches your needs).
- Return validation errors from actions with `fail(400, {...})` and render them in an error summary.

## Dependency management

- Commit the lockfile; use `npm ci`; pin exact versions for `svelte`, `@sveltejs/kit`, `@sveltejs/vite-plugin-svelte`, `vite`, and the adapter, and upgrade them together.
- Verify third-party Svelte libraries support Svelte 5 runes before adopting; prefer small libraries and platform features.

## Security requirements

- Svelte escapes text interpolation and attributes. `{@html ...}` renders raw HTML: forbid it unless sanitized (DOMPurify with an allow-list) and reviewed.
- Configure SvelteKit's built-in CSRF origin check for form submissions (on by default; do not disable it without a replacement control) and set a CSP via `kit.csp` with nonce or hash mode so inline hydration scripts are allowed without `'unsafe-inline'`.
- Do not store per-user data in module-level variables on the server; use `event.locals` populated in `hooks.server.ts`.
- Only variables from `$env/static/public` or `$env/dynamic/public` (prefix `PUBLIC_`) reach the browser; keep secrets in `$env/*/private`, which cannot be imported by client code.
- Authorize in `load` functions and actions *and* in a hook for broad rules; remember layouts' `load` functions do not protect child endpoints, and `+server.ts` endpoints need their own checks.
- Validate all inputs with a schema; validate redirect targets and URLs as in [frontend security](../../03-frontend/frontend-security.md).

## Testing strategy

- Component tests with Vitest and `@testing-library/svelte` (browser mode or jsdom), querying by role and label; add `axe-core` checks.
- End-to-end tests with Playwright against a production build (`vite build` then `vite preview`), including no-JavaScript form submission, keyboard flows, headers, and authorization of each route and endpoint.
- Unit-test `load` functions, actions, and hooks with mocked `event` objects; test cancellation and error states.

## Performance considerations

- Svelte compiles to small, targeted DOM updates with no virtual DOM; the main cost is usually data loading and third-party code.
- Use SvelteKit preloading (`data-sveltekit-preload-data`) sensibly, prerender what is static, stream non-essential data from `load` with promises, and lazy-load heavy components with dynamic `import()`.
- Use responsive images (`@sveltejs/enhanced-img` or equivalent) with dimensions; self-host fonts; follow [rendering and performance](../../03-frontend/rendering-and-performance.md).

## Deployment standards

- Choose the adapter for the target (`adapter-node` for containers, static adapter for prerendered sites, or a platform adapter) and test the production output, not just the dev server.
- Serve hashed assets with immutable caching; configure security headers in `hooks.server.ts` or at the edge. With `adapter-node`, set the `ORIGIN` and trusted proxy headers correctly so CSRF and URL handling work behind a proxy.
- Gate deploys on `svelte-check`, lint, tests, bundle budgets, and `npm audit`; retain rollback builds.

## Common anti-patterns

- `{@html}` with user data; disabling CSRF checks to make a form work.
- Module-level mutable state on the server shared across requests.
- Using `$effect` to copy and synchronize state instead of `$derived`.
- Fetching private data in a universal `load` (it runs in the browser too).
- Relying on layout `load` for authorization of child routes or endpoints.
- Missing keys in `{#each}`; silencing accessibility warnings.
- Mixing Svelte 4 and Svelte 5 idioms in the same component.

## Production readiness checklist

- [ ] Svelte and SvelteKit versions pinned and upgraded together; Node.js version meets the SvelteKit requirement.
- [ ] `svelte-check`, lint, and accessibility warnings are errors in CI.
- [ ] No unreviewed `{@html}`; CSP via `kit.csp`; CSRF origin check enabled; secrets only in private env modules.
- [ ] Forms work without JavaScript and are enhanced; loading, empty, and error states covered.
- [ ] Every route, action, and `+server.ts` endpoint authorizes on the server.
- [ ] Production build tested end to end in multiple browsers; budgets enforced.

## Implementation examples

```ts
// +page.server.ts
import { fail, redirect } from "@sveltejs/kit";
import type { Actions } from "./$types";

export const actions: Actions = {
  default: async ({ request, locals }) => {
    if (!locals.user) redirect(303, "/login");
    const data = await request.formData();
    const email = String(data.get("email") ?? "").trim();
    if (!/^\S+@\S+\.\S+$/.test(email)) return fail(400, { email, errors: { email: "Enter an email like name@example.com." } });
    // persist, then redirect (post/redirect/get)
    redirect(303, "/welcome");
  },
};
```

```svelte
<script lang="ts">
  import { enhance } from "$app/forms";
  let { form } = $props();
</script>
<form method="POST" use:enhance>
  <label for="email">Email address</label>
  <input id="email" name="email" type="email" autocomplete="email" value={form?.email ?? ""}
         aria-invalid={form?.errors?.email ? "true" : undefined} aria-describedby={form?.errors?.email ? "email-err" : undefined}>
  {#if form?.errors?.email}<p id="email-err">{form.errors.email}</p>{/if}
  <button>Continue</button>
</form>
```

These snippets use the same server-validated, progressively enhanced form pattern that is tested with a plain Node server in the [frontend examples](../../examples/frontend-a11y/README.md); they have not been executed in a Svelte test run in this repository. Check SvelteKit 3 API details against the current documentation before use.

## References

- [Svelte documentation](https://svelte.dev/docs/svelte/overview); checked 2026-12-07.
- [SvelteKit documentation](https://svelte.dev/docs/kit/introduction).
- [SvelteKit: Form actions](https://svelte.dev/docs/kit/form-actions) and [Configuration (csp, csrf)](https://svelte.dev/docs/kit/configuration).
- [Svelte: Testing](https://svelte.dev/docs/svelte/testing).
- [Svelte: Accessibility warnings](https://svelte.dev/docs/svelte/compiler-warnings).
- npm registry data for `svelte` (latest 5.60.2) and `@sveltejs/kit` (latest 3.5.0), read 2026-12-07.

## Last reviewed

2026-12-07
