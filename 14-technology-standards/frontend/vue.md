---
id: technology.frontend.vue
status: draft
owner: Frontend Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Vue

## Version context

Pin Vue, router, state tooling, and build tool as a compatible set; check the official migration guide before major upgrades.

## Architecture and structure

Use single-file components for cohesive UI and organize features by domain. Composition API suits reusable stateful logic and TypeScript-heavy work; preserve Options API conventions in established code unless there is a reason to migrate.

## Conventions and dependencies

Use Vue's compiler and type checking. Keep composables focused and avoid hidden global mutable state. Use Pinia only for genuinely shared application state. Commit the chosen package-manager lockfile.

## Security, testing, performance

Vue templates escape text by default. Treat v-html as an injection sink and render only sanitized trusted content. Test component behavior, router flows, form errors, and keyboard accessibility. Avoid deep watchers and oversized reactive graphs; measure bundle and update cost.

## Deployment and anti-patterns

Serve a production build with correct base path, headers, and cache policy. Avoid mixing multiple state systems, mutating props, index keys in reorderable lists, and globally sharing user-specific state.

## Production readiness

- [ ] Vue/tooling versions and TypeScript checks align
- [ ] Forms, routes, and failure states are tested accessibly
- [ ] v-html and reactive data exposure are reviewed
- [ ] Production build and browser targets are verified

## References

- Vue guide: https://vuejs.org/guide/introduction.html
- Vue security: https://vuejs.org/guide/best-practices/security.html

## Last reviewed

2026-12-05
