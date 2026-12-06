---
id: technology.frontend.svelte
status: draft
owner: Frontend Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Svelte

## Version context

Pin Svelte, SvelteKit, and adapter versions together. Svelte 5 changes reactivity APIs; follow the selected project's mode and official migration guidance rather than mixing idioms accidentally.

## Architecture and structure

Use SvelteKit routes and server/load boundaries when the application needs routing or server rendering. Keep domain logic independent of component files and isolate server-only modules.

## Conventions and dependencies

Use the project's Svelte/TypeScript checking and lint/format tools. Keep stores or runes scoped to the needed lifetime; avoid hidden cross-user state on a server. Lock dependencies and validate runtime inputs.

## Security, testing, performance

Use escaped templates; treat raw HTML directives and server actions as security boundaries. Authorize on the server and protect secrets from browser code. Test component interaction, SSR routes, forms, and authorization failures. Measure hydration and client JS before adding complexity.

## Deployment and anti-patterns

Choose a SvelteKit adapter that matches hosting semantics; verify streaming, cookies, and caching on the target. Avoid server-global mutable user state, raw HTML from untrusted sources, and assuming a static adapter supports server behavior.

## Production readiness

- [ ] Svelte/SvelteKit/adapter/runtime compatibility is pinned
- [ ] Server authorization and client/server boundaries are tested
- [ ] Raw HTML and shared-state risks are reviewed
- [ ] Target adapter, caching, and SSR behavior are validated

## References

- Svelte documentation: https://svelte.dev/docs
- SvelteKit documentation: https://svelte.dev/docs/kit/introduction

## Last reviewed

2026-12-05
