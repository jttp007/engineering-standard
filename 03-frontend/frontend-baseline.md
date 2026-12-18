---
id: frontend.baseline
status: draft
owner: Frontend Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Frontend engineering baseline

## Objective

Deliver interfaces that are usable by everyone, secure, fast on real devices, and consistent, with predictable states. This page is the entry point for frontend work: it states the rules that apply to every frontend task and routes to the focused standards.

## Scope

Applies to web user interfaces built with HTML, CSS, and JavaScript or TypeScript, with or without a framework. Framework specifics are in the [technology guides](../14-technology-standards/README.md). API contracts, auth, and server behavior are in [API design](../04-backend/api-design.md) and [authentication](../06-security/authentication.md).

## Which standard to read

| Task | Read |
| --- | --- |
| Any markup, interaction, color, focus, or ARIA decision | [Accessibility and semantic HTML](accessibility-and-semantic-html.md) |
| Forms, validation, loading, empty, error, and success states | [Forms and UI states](forms-and-ui-states.md) |
| Splitting UI into components, design tokens, design system, consistency | [Component architecture and design systems](component-architecture-and-design-systems.md) |
| Where data and state live, fetching, caching, races | [State management and data fetching](state-management-and-data-fetching.md) |
| SSR, static, client rendering, hydration, Core Web Vitals, budgets | [Rendering and performance](rendering-and-performance.md) |
| XSS, CSP, CSRF, cookies, redirects, third-party scripts | [Frontend security](frontend-security.md) |
| Breakpoints, reflow, browser support, progressive enhancement | [Responsive design and browser compatibility](responsive-design-and-browser-compatibility.md) |
| Translations, plurals, number, money, and date formatting, time zones, right-to-left | [Internationalization and localization](internationalization-and-localization.md) |
| Public pages in search results and link previews: status codes, canonical URLs, sitemaps, hreflang | [SEO and discoverability](seo-and-discoverability.md) |
| Icons and visual assets, page shell and navigation, sign-in pages, home pages, search, and which pattern to use for dialogs, menus, toasts, and tables | [UI patterns and page recipes](ui-patterns-and-page-recipes.md) |
| Build tooling, dev server, environment variables, bundle output | [Vite](../14-technology-standards/frontend/vite.md) |
| Framework-specific rules | [React](../14-technology-standards/frontend/react.md), [Next.js](../14-technology-standards/frontend/nextjs.md), [Vue](../14-technology-standards/frontend/vue.md), [Angular](../14-technology-standards/frontend/angular.md), [Svelte](../14-technology-standards/frontend/svelte.md) |

## Requirements for every frontend change

- **Start from the platform.** Use semantic HTML and native controls (`button`, `a`, `input`, `dialog`, `details`) before custom widgets. A custom widget MUST match a published pattern (see [accessibility](accessibility-and-semantic-html.md)).
- **Meet WCAG 2.2 Level AA** unless a stricter law, contract, or customer requirement applies. Automated checks are necessary and insufficient; the keyboard and a screen reader are part of review.
- **Design every state.** Each data-driven view has loading, empty, error, success, and disabled states, and the forms have recoverable error handling.
- **The server is authoritative.** Client validation, permission hiding, and feature flags improve experience; they are not enforcement. See [forms](forms-and-ui-states.md#validation) and [security](frontend-security.md).
- **Encode output for its context.** Never insert untrusted data as HTML, a URL, or script. Use framework bindings; if raw HTML is unavoidable, use a reviewed sanitizer.
- **Measure.** Set a performance budget from real user journeys and check Core Web Vitals with field data; do not optimize from intuition.
- **Declare supported browsers** and degrade gracefully outside them.
- **Reuse before building.** Use the existing design system, tokens, and components; extend them rather than forking.
- **Do not add a dependency** (component library, state library, animation library) without a justification that covers size, accessibility, security maintenance, and removal cost.

## Evidence in this repository

The [frontend examples](../examples/frontend-a11y/README.md) run in a real Chrome browser and in jsdom: axe scans of every UI state, keyboard-only completion, focus management, reflow at 320 px, security headers and a CSP that blocks inline script, output encoding, open-redirect rejection, and a React component tested by role. Passing tests are evidence about that example, not proof for your application.

## AI agent instructions

Inspect the existing design system, components, routing, build tool, and supported browsers before changing UI. Route to the focused standard for the task. Run the project's lint, type check, unit tests, and accessibility checks, and describe what you checked by keyboard or in a browser, not only what compiled. If you could not run the UI, say so. Do not claim accessibility or performance without a measurement.

## Verification checklist

- [ ] Semantic structure, keyboard flow, focus visibility, and accessible names reviewed.
- [ ] Narrow (320 px) and wide layouts checked; no horizontal scrolling for content.
- [ ] Loading, empty, error, success, and disabled states exist and are announced.
- [ ] Untrusted data is encoded for its context; no new raw HTML, `eval`, or unsafe URL sinks.
- [ ] Performance budget and Core Web Vitals impact assessed for user-visible changes.
- [ ] Automated accessibility scan passes and a manual keyboard pass was done.

## References

- [WCAG 2.2](https://www.w3.org/TR/WCAG22/), W3C Recommendation, 12 December 2024; checked 2026-12-07.
- [Core Web Vitals](https://web.dev/articles/vitals); checked 2026-12-07.
- [MDN: Accessibility](https://developer.mozilla.org/docs/Web/Accessibility).
- Executable evidence: [frontend examples](../examples/frontend-a11y/README.md).

## Last reviewed

2026-12-07
