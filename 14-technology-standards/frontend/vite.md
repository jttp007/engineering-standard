---
id: technology.frontend.vite
status: draft
owner: Frontend Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Vite

## Version context

- On 2026-12-07 the latest stable `vite` is **8.4.1** (npm `latest`, published 2026-12-02; Node.js `^20.19.0 || >=22.12.0`). Vite 8 builds with **Rolldown** (a Rust bundler) and is configured through `build.rolldownOptions`; earlier majors used Rollup and esbuild. Check the migration guide before moving from 6 or 7.
- Official support policy (vite.dev/releases): regular patches go to the newest minor (8.4); important fixes and security patches go to 7.3 and 8.3; security patches only go to 6.4 and 8.2; older versions are unsupported. Stay on the newest minor of a supported major and plan an upgrade at least every 12 months.
- Default production target is Baseline Widely Available as of a date fixed per major (for Vite 8: Chrome and Edge 111, Firefox 114, Safari 16.4). Align this with your [browser support policy](../../03-frontend/responsive-design-and-browser-compatibility.md).
- Framework plugins: `@vitejs/plugin-react` 6.3.1 (requires Vite 8), `@vitejs/plugin-vue`, and `@sveltejs/vite-plugin-svelte`. Vitest 5.1.2 supports Vite 6 to 8. SvelteKit, Nuxt, Astro, and React Router build on Vite.
- Vite is a dev server and build tool, not a framework: it does not provide routing, data loading, or server rendering by itself.
- The tested example is `examples/frontend-vite` (Vite 8.4.1, React 19.3.1, Node.js 22.23.5): see [its README](../../examples/frontend-vite/README.md).

## Recommended architecture

- Use Vite for single-page applications, component libraries, and as the build layer under meta-frameworks. For SEO-critical or server-rendered applications choose a framework (Next.js, SvelteKit, Nuxt, React Router framework mode) and record the decision (see [rendering and performance](../../03-frontend/rendering-and-performance.md)).
- Use `index.html` at the project root as the entry; scripts are `<script type="module" src="...">`. Keep inline scripts out of it so a strict CSP works.
- Put static files that must keep their names in `public/`; import everything else from source so it is fingerprinted.
- Keep one `vite.config` (`.mjs` or `.ts`) with `defineConfig`; derive differences between development and production from `mode` or `command`, not from copies of the file.
- Use dynamic `import()` for route-level and rarely used code; Vite splits chunks and preloads them. Do not hand-tune `manualChunks`/`codeSplitting` without measurement.
- Server-side rendering with Vite is a framework concern; use the framework's integration rather than a custom SSR setup unless you maintain that infrastructure.

## Project structure

```text
index.html
vite.config.mjs
.env, .env.production       public configuration only (VITE_ variables)
.env.local, .env.*.local    git-ignored, local overrides
src/                        main.jsx, features, lib
public/                     files copied as-is (robots.txt, favicon)
tests/
```

## Coding conventions

- Use ES modules throughout; `type: "module"` in `package.json`.
- Read configuration with `import.meta.env.VITE_*` through one `config` module that validates it at startup. Use `import.meta.env.MODE`, `PROD`, and `DEV` for build-time switches; they are replaced statically, so dead branches are removed.
- Reference assets by import (`import logo from "./logo.svg"`) or `new URL("./x.png", import.meta.url)` so they are hashed. Use `?url`, `?raw`, and `?inline` queries deliberately; `?raw` and `?inline` embed content in JavaScript.
- Use path aliases through `resolve.alias` and mirror them in `tsconfig` `paths`. Type `import.meta.env` through `vite/client` types and a `vite-env.d.ts`.
- Type-check separately (`tsc --noEmit`): Vite transpiles TypeScript but does not type-check.
- Keep plugin use small; each plugin is code that runs at build time with full access to your files and environment.

## Dependency management

- Commit the lockfile; install with `npm ci`; pin exact versions of `vite`, its framework plugin, and the test runner, and upgrade them together.
- Keep the Node.js version in `engines`, `.nvmrc` or `.node-version`, and CI the same, and at or above the Vite requirement.
- Treat plugins and `postinstall` scripts as supply-chain risk: prefer official or well-maintained plugins, review new ones, and run `npm audit` in CI.
- Declare browser-only libraries as `dependencies` or `devDependencies` consistently; the bundler includes whatever the code imports.

## Security requirements

- **Environment exposure.** Only variables prefixed `VITE_` are copied into client code, as plain strings. Never put API secrets, tokens, or private keys in `VITE_` variables or `.env` files that are bundled. Do not set `envPrefix` to an empty string or a broad prefix. The example tests prove that an unprefixed secret stays out of the bundle and that a `VITE_`-prefixed one is published.
- **Local env files.** Git-ignore `.env.local` and `.env.*.local` (add `*.local`); do not commit real secrets in any `.env` file.
- **Dev server.** Run it on loopback (`server.host` defaults to localhost) and do not expose it to a network, tunnel, or public cloud environment. Dev-server file-access bugs have been fixed in the past (for example CVE-2025-30208), so keep Vite patched and keep `server.fs.strict` enabled. If you must expose it, restrict `server.allowedHosts` and never enable `server.cors` for all origins unnecessarily. The dev server is not a production server; use `vite preview` only for local checks, not for hosting.
- **CSP.** Production output uses external module scripts, which work with `script-src 'self'`. Do not add inline scripts to `index.html`; if a plugin injects inline code, hash or nonce it. If you use `build.modulePreload` polyfills or `html.cspNonce`, check the resulting HTML. The example asserts there are no inline scripts and no inline event handlers.
- **Source maps.** `build.sourcemap` is off by default; keep it off for public hosting, or use `hidden` and upload maps to the error tracker only.
- **Subresource Integrity and third-party code.** Bundle and pin third-party libraries instead of loading them from a CDN at runtime; see [frontend security](../../03-frontend/frontend-security.md).
- Escape and sanitize data as usual: Vite does not change XSS risk.

## Testing strategy

- Use **Vitest** for unit and component tests; it reuses `vite.config` so transforms and aliases match the build. Set `environment: "jsdom"` for DOM tests (see the React tests in [frontend-a11y](../../examples/frontend-a11y/README.md)) and add `axe-core` checks.
- Test the **production build**, not only the dev server: run `vite build`, serve `dist` with `vite preview`, and run Playwright against it for keyboard, accessibility, and CSP behavior.
- Add build-output checks to CI: no secrets in the bundle, no inline scripts, fingerprinted assets, expected chunks, and size budgets. The example does this in `tests/build.test.mjs` (9 tests).
- Test with the same Node.js version as production builds.

## Performance considerations

- Dev-server startup and hot updates are fast because source is served as native ES modules and dependencies are pre-bundled; large dependency graphs and barrel files can still slow them. Import from specific modules rather than large barrel files.
- Production: keep initial JavaScript within the budgets in [rendering and performance](../../03-frontend/rendering-and-performance.md); use `rollup-plugin-visualizer` or the Rolldown analysis tools to find what is large; split by route; lazy-load heavy widgets.
- Let `assetsInlineLimit` keep small assets inline and larger ones hashed; compress with Brotli or gzip at the server or CDN.
- Use `build.target` no lower than your support policy requires; lower targets add transforms and size.
- Use the generated manifest (`build.manifest`) for backend integration and preload hints.

## Deployment standards

- Run `vite build` in CI on a pinned Node.js; deploy the `dist` directory to static hosting or a CDN. Serve `/assets/*` with `Cache-Control: public, max-age=31536000, immutable` and `index.html` with revalidation.
- For single-page applications with client routing, configure history fallback to `index.html` for navigation requests only; return real 404 responses for missing assets and API paths.
- Set `base` when serving from a sub-path or CDN origin, and verify asset URLs in the output.
- Set security headers (CSP, `nosniff`, `Referrer-Policy`) at the server or CDN, since Vite does not add them to deployed files.
- Keep previous builds available for rollback; do not mutate files in place.
- Build once and promote the same artifact across environments; inject only public runtime configuration through a documented mechanism (for example a small `/config.json` fetched at start), because `VITE_` values are baked in at build time.

## Common anti-patterns

- Secrets in `VITE_` variables, or `envPrefix: ""`.
- Hosting with the dev server or `vite preview`, or exposing the dev server publicly.
- Assuming Vite type-checks; shipping with TypeScript errors.
- Importing large libraries through barrel files or copying them into `public/`.
- Publishing source maps with sensitive comments, or serving `dist` with no immutable cache headers.
- Inline scripts in `index.html` that force `'unsafe-inline'` in the CSP.
- Different Node.js versions in development and CI; unpinned plugins.
- Building a custom SSR pipeline when a framework already provides it.

## Production readiness checklist

- [ ] Supported Vite major and newest minor pinned with the framework plugin; Node.js version matches the requirement.
- [ ] `VITE_` variables reviewed as public; secrets absent from bundle (tested); `*.local` env files git-ignored.
- [ ] Production build tested (preview server plus end-to-end and accessibility checks).
- [ ] No inline scripts; CSP and security headers set at the server or CDN.
- [ ] Assets fingerprinted and cached immutably; HTML revalidated; SPA fallback correct.
- [ ] Size budgets enforced in CI; source maps not public.
- [ ] Type-check, lint, unit tests, and `npm audit` run in CI; rollback build retained.

## Implementation examples

A minimal configuration (from the tested example):

```js
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  build: { target: "baseline-widely-available", sourcemap: false, manifest: true },
  server: { host: "127.0.0.1", strictPort: true },
  preview: { host: "127.0.0.1", strictPort: true },
});
```

A build-output test that fails if a secret reaches the bundle:

```js
execFileSync("node_modules/.bin/vite", ["build"], { env: { ...process.env, SECRET_TOKEN: "sentinel" } });
const bundle = readdirSync("dist/assets").map((f) => readFileSync(`dist/assets/${f}`, "utf8")).join("\n");
assert.ok(!bundle.includes("sentinel"));
```

Run all of it with `npm ci && npm test` in `examples/frontend-vite`.

## References

- [Vite guide](https://vite.dev/guide/); checked 2026-12-07.
- [Vite releases and support policy](https://vite.dev/releases).
- [Vite: Env variables and modes](https://vite.dev/guide/env-and-mode).
- [Vite: Building for production](https://vite.dev/guide/build).
- [Vite: Server options](https://vite.dev/config/server-options) and [Build options](https://vite.dev/config/build-options).
- [Vite: Migration guide](https://vite.dev/guide/migration).
- [Vitest documentation](https://vitest.dev/).
- [Rolldown](https://rolldown.rs/).
- npm registry data for `vite` (latest 8.4.1), `@vitejs/plugin-react` (6.3.1), and `vitest` (5.1.2), read 2026-12-07.
- Executable evidence: [Vite example](../../examples/frontend-vite/README.md).

## Last reviewed

2026-12-07
