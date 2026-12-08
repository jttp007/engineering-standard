---
id: technology.frontend.svelte
status: draft
owner: Frontend Standards Maintainer
last_reviewed: 2026-12-08
next_review: 2027-06-08
---
# Svelte and SvelteKit

## Version context

Checked 2026-12-08:

- **Releases.** The latest stable `svelte` is **5.60.2** (published 2026-12-04) and `@sveltejs/kit` is **3.5.1** (published 2026-12-07). SvelteKit 3.0.0 shipped on 1 October 2026; 2.x is still published on the `version-2` tag (2.70.4). No long-term-support schedule was found for either project: stay on the latest major and upgrade within weeks of a release.
- **SvelteKit 3 needs** Node.js 22.17, Svelte 5.57.1, Vite 8.0.12, `@sveltejs/vite-plugin-svelte` 7, and TypeScript 6 or 7.1 (it refuses 7.0). `svelte-check` 4.7.9 accepts TypeScript 5 or 6 only, so the example pins TypeScript 6.0.3.
- **SvelteKit 3 changes that matter here** (from the [migration guide](https://svelte.dev/docs/kit/migrating-to-sveltekit-3)): `svelte.config.js` is gone and its options go to the `sveltekit()` Vite plugin; `csrf.checkOrigin` is removed, so the origin check is always on and `csrf.trustedOrigins` lists exceptions; cookies without a `path` default to `/`; `$lib` becomes a `#lib` subpath import with file extensions; any `server` directory or filename segment is server-only; `$app/stores` is removed in favour of `$app/state`; enhanced form actions answer with the status passed to `fail()`; `handleError` receives every error and can set the status.
- **Advisories in 2026.** CVE-2026-114060 (medium, fixed in 3.0.0): an open redirect through enhanced form submissions on routes that accept paths starting with `//`. CVE-2026-128118 (high, fixed in 3.1.1): server-only imports reached through `src/params.js` could put server secrets in the client bundle. Patch within the SLA in [vulnerability management](../../06-security/vulnerability-management.md).
- Svelte 5 uses **runes** (`$state`, `$derived`, `$effect`, `$props`, `$props.id()`) and snippets; Svelte 4 patterns (`export let`, `$:`) are legacy.
- The tested example is [`examples/sveltekit`](../../examples/sveltekit/README.md): SvelteKit 3.5.1 with `adapter-node`, 102 test cases against the built server.

## Recommended architecture and structure

- Use SvelteKit for applications. Use plain Svelte with [Vite](vite.md) only for embedded widgets.
- Load anything that needs a session in server `load` functions (`+page.server.ts`), mutate through form actions, and expose JSON through `+server.ts` endpoints. Treat all three as public HTTP endpoints.
- **Authorization lives in a data layer**, not in a layout. Layout and page `load` functions run in parallel, so a redirect from the layout does not stop the page's `load` from running, and layout data is not re-checked on every navigation. In the example every data-layer function reads the session itself through `getRequestEvent()`, and pages turn a missing session into a redirect while endpoints answer 401.
- Keep data in `src/lib/server/` (server-only by rule) and framework-free logic (validation, redirect checks, formatting) in `src/lib/`.
- Module-level state on the server is shared by every request and every user. Keep only process-wide data there, never "the current user"; put per-request data in `event.locals`.

```text
src/
  hooks.server.ts       init (configuration check), handle (session lookup, headers), handleError
  lib/                  framework-free modules, imported as #lib/....ts
  lib/server/           sessions, data layer (server-only)
  routes/               +page.server.ts (load, actions), +page.svelte, +server.ts, +error.svelte
vite.config.ts          sveltekit({ adapter, csp, csrf, compilerOptions })
```

## Conventions and dependencies

- Pin `svelte`, `@sveltejs/kit`, the adapter, `vite`, `@sveltejs/vite-plugin-svelte`, `svelte-check`, and TypeScript exactly; commit the lockfile; run `svelte-check --fail-on-warnings` in CI so accessibility warnings fail the build.
- In SvelteKit 3, `tsconfig.json` extends `$app/tsconfig` and must keep `$app/types` in `types` if it sets `types` at all; the build warns otherwise.
- Use `use:enhance` on every form so it works without JavaScript and is enhanced with it. Pass `update({ reset: false })` when a failed submission should keep what the user typed, and move focus to the error after `await tick()`.
- **Use `defaultValue`, not `value`, on inputs that echo a failed submission.** With `value={form?.name ?? ""}`, hydration overwrites whatever the user typed before the JavaScript loaded. The example's first browser test runs failed intermittently because the typed username was cleared that way; a test now holds the scripts back, types, and checks that the text survives.
- Use `$props.id()` for label and `aria-describedby` IDs.
- Return `fail(status, data)` with only the fields the page needs; in SvelteKit 3 the status reaches the browser for enhanced submissions too (the example's test sees 422).

## Security requirements

- **CSP.** Configure `csp` in the `sveltekit()` plugin with `mode: "auto"`: SvelteKit adds a per-response nonce (or hashes for prerendered pages) to the scripts and styles it generates. Two places break a `style-src` without `'unsafe-inline'`: the default `app.html` wraps the body in `<div style="display: contents">` (move it to a class), and SvelteKit's route announcer hides itself with a style attribute. Allow that one attribute with `'unsafe-hashes'` and its hash; without it the announcer is not hidden and each page title appears on screen after navigation. The example's tests check both.
- **CSRF.** SvelteKit refuses cross-origin `POST`, `PUT`, `PATCH`, and `DELETE` requests with form content types (`application/x-www-form-urlencoded`, `multipart/form-data`, `text/plain`) with a plain-text 403, before hooks run, so that response carries none of the headers set in `handle`. It does not check JSON requests: a cookie-authenticated `+server.ts` endpoint compares `Origin` with `url.origin` itself. Keep `trustedOrigins` empty unless a named third party must post forms.
- **Origin.** `adapter-node` takes the public URL from `ORIGIN` (or the protocol and host headers you name); SvelteKit's CSRF check and `url.origin` depend on it. Check it in the `init` hook: `adapter-node` awaits `init` before listening, so a throw ends the process with status 1.
- **Cookies.** `cookies.set` defaults to `httpOnly`, `sameSite: "lax"`, and `secure` except on `http://localhost`. For a `__Host-` cookie set `secure: true` explicitly, and delete it with the same options: `cookies.delete(name, { path: "/" })` on localhost omits `Secure`, the browser ignores it, and sign-out leaves the cookie (the example's mutation test shows this).
- **Data sent to the page.** Everything a `load` function returns is serialized into the page or the `__data.json` used for client-side navigation; return only display fields. The example's test reads `__data.json` directly to check the same rules apply there.
- **Errors.** `handleError` receives every error in SvelteKit 3. Log unknown errors with a reference and return only a generic message and the reference.
- **Caching.** SvelteKit sets no `Cache-Control` on rendered pages. Pages that read the session need `private, no-store`; the example sets it in `handle` unless a route set its own.
- Never use `{@html}` with untrusted content without a sanitizer; keep secrets in server-only modules and private environment variables.

## Testing strategy

- Unit-test framework-free modules with `node --test`.
- Run Playwright against the built server (`vite build`, then `node build`), not `vite dev`: CSRF checks apply only in production builds.
- Test each action and endpoint without JavaScript as well as enhanced, the data endpoint (`__data.json`) without a session and for another user's record, cross-origin form posts, cookie attributes and deletion, headers on pages, endpoints, and errors, and focus after a failed submission.
- Hold back the application's scripts with `page.route` to test what happens to input typed before hydration.
- Start the built server as a child process with bad configuration and expect a non-zero exit.

## Performance considerations

- Server `load` for data, streaming promises for slow parts, and `data-sveltekit-preload-data="hover"` for likely navigations.
- `adapter-node` serves `/_app/immutable/` with `public,max-age=31536000,immutable` (checked by the example); in SvelteKit 3 it serves only files known at build time.
- `version.pollInterval` now defaults to one hour; set it to suit your release cadence.

## Deployment standards

- Build once, run `node build` as a non-root user with `ORIGIN`, `PORT`, and, behind a proxy, `PROTOCOL_HEADER`, `HOST_HEADER` and `ADDRESS_HEADER` with `XFF_DEPTH`; set `BODY_SIZE_LIMIT` deliberately.
- With more than one instance: shared session and rate-limit stores.
- Health checks on an endpoint that reads no session.

## Frontend standards mapping

Apply [frontend security](../../03-frontend/frontend-security.md), [forms and UI states](../../03-frontend/forms-and-ui-states.md), [accessibility and semantic HTML](../../03-frontend/accessibility-and-semantic-html.md), and [rendering and performance](../../03-frontend/rendering-and-performance.md).

## Common anti-patterns

- Authorization only in `+layout.server.ts` or in `handle`.
- `value=` on inputs in server-rendered forms that users can type into before hydration.
- Inline `style` attributes with a strict CSP; dropping the announcer's hash.
- `cookies.delete(name)` for a cookie set with explicit `secure: true`.
- JSON endpoints that trust cookies without checking `Origin`; `trustedOrigins: ["*"]`.
- Returning whole records from `load`; per-user data in module scope.
- `{@html}` with unsanitized input; testing only against `vite dev`.

## Production readiness checklist

- [ ] SvelteKit 3.1.1 or later, Svelte, adapter and Vite pinned; `npm audit` clean; `svelte-check --fail-on-warnings` in CI.
- [ ] Every `load`, action and endpoint goes through a data layer that checks the session; other users' records answer 404.
- [ ] CSP in `mode: "auto"` without `'unsafe-inline'`, the announcer hash, and no inline styles in `app.html`; security headers from `handle`.
- [ ] `ORIGIN` checked in `init`; `trustedOrigins` empty or justified; `Origin` checked in JSON endpoints.
- [ ] `__Host-` cookies with `secure: true`, deleted with the same options; server-side session revocation.
- [ ] Forms work without JavaScript, keep input across hydration, and move focus to errors.
- [ ] Rendered pages `private, no-store`; immutable assets cached.
- [ ] Playwright and axe pass against `node build`.

## Implementation examples

From [`examples/sveltekit`](../../examples/sveltekit/README.md). The plugin configuration:

```ts
sveltekit({
  adapter: adapter(),
  csp: {
    mode: "auto",
    directives: {
      "default-src": ["self"],
      "script-src": ["self"],
      "style-src": ["self", "unsafe-hashes", "sha256-S8qMpvofolR8Mpjy4kQvEm7m1q8clzU4dfDH0AmvZjo="],
      "object-src": ["none"],
      "base-uri": ["self"],
      "form-action": ["self"],
      "frame-ancestors": ["none"],
    },
  },
  csrf: { trustedOrigins: [] },
});
```

A form action that checks the session through the data layer and answers with the right status:

```ts
export const actions: Actions = {
  default: async ({ request }) => {
    const form = await request.formData();
    const values = { name: text(form.get("name"), 200), budget: text(form.get("budget"), 40) };
    const parsed = parseProject(formFields(form));
    return orSignIn("/projects", () => {
      if (!parsed.ok) {
        listProjects(); // check the session before answering with validation errors
        return fail(422, { errors: parsed.errors, values, message: "" });
      }
      const { id } = createProject(parsed.data); // reads the session itself
      redirect(303, `/projects/${id}`);
    });
  },
};
```

## References

- [Svelte documentation](https://svelte.dev/docs/svelte/overview) (checked 2026-12-08)
- [SvelteKit documentation](https://svelte.dev/docs/kit/introduction)
- [Migrating to SvelteKit 3](https://svelte.dev/docs/kit/migrating-to-sveltekit-3)
- [SvelteKit: Form actions](https://svelte.dev/docs/kit/form-actions)
- [CVE-2026-114060](https://advisories.gitlab.com/npm/@sveltejs/kit/CVE-2026-114060/) and [CVE-2026-128118](https://advisories.gitlab.com/npm/@sveltejs/kit/CVE-2026-128118/)
- npm registry data for `svelte` (5.60.2) and `@sveltejs/kit` (3.5.1), read 2026-12-08
- [SvelteKit example](../../examples/sveltekit/README.md)

## Last reviewed

2026-12-08. Versions checked on that date; the example ran with SvelteKit 3.5.1, Svelte 5.60.2, `adapter-node` 6.0.7 and Node.js 22.23.5. Review again with each SvelteKit minor release that changes security behaviour.
