---
id: frontend.rendering-and-performance
status: draft
owner: Frontend Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Rendering and performance

## Objective

Choose a rendering strategy deliberately, meet the Core Web Vitals thresholds for real users, and keep performance from regressing by enforcing budgets in CI.

## Scope

Covers rendering strategies, hydration, Core Web Vitals, JavaScript and CSS budgets, images, fonts, code splitting, caching, and measurement. Framework specifics are in the [technology guides](../14-technology-standards/frontend/react.md). General performance engineering is in [performance baseline](../11-performance-and-scaling/performance-baseline.md).

## Engineering principles

- **Ship less.** The fastest code is code that is not sent. Every dependency and component has a byte and CPU cost.
- **Measure real users first.** Lab tools find causes; field data (RUM) decides whether there is a problem.
- **HTML first.** Meaningful content in the initial HTML beats content assembled by JavaScript.
- **Budgets are tests.** A budget that is not enforced in CI is a wish.

## Requirements

### Choose a rendering strategy

| Strategy | Use when | Watch for |
| --- | --- | --- |
| Static generation (SSG) | Content changes rarely and is the same for everyone. | Rebuild time; stale content between deploys. |
| Incremental or on-demand revalidation | Mostly static with periodic or event-driven updates. | Cache invalidation correctness; never cache personalized data in shared caches. |
| Server rendering (SSR, including streaming) | Per-request or personalized content that needs fast first paint and SEO. | Server cost and latency; slow data blocking the shell; stream the shell and suspend slow parts. |
| Client rendering (CSR) | Authenticated, highly interactive tools where first-load SEO does not matter; commonly built with [Vite](../14-technology-standards/frontend/vite.md). | Blank page until JS runs; large bundles; must ship a useful loading state. |
| Islands or partial hydration | Mostly content with a few interactive widgets. | Cross-island state; hydrating only what needs it. |

- Default to the least client JavaScript that delivers the experience. Document the choice and the reason per route type in an ADR or the app README.
- Never put per-user data in a response that a shared cache or CDN may store without `Cache-Control: private` or `no-store` and a correct `Vary`.

### Hydration

- Server and client must render the same initial markup. Do not branch on `window`, `Date.now()`, `Math.random()`, or locale formatting during the first render; move such values into an effect or pass them from the server.
- Treat hydration mismatch warnings as defects. Fix them; do not suppress them.
- Keep interactive islands small and hydrate on need (visible, idle, interaction) where the framework supports it.

### Core Web Vitals targets

Measure at the 75th percentile of real page loads, separately for mobile and desktop.

| Metric | Good | Poor |
| --- | --- | --- |
| Largest Contentful Paint (LCP) | 2.5 s or less | over 4 s |
| Interaction to Next Paint (INP) | 200 ms or less | over 500 ms |
| Cumulative Layout Shift (CLS) | 0.1 or less | over 0.25 |

- Collect field data with the `web-vitals` library or the platform's RUM and report it with route, device class, and release. Use the Chrome User Experience Report for public sites.
- Treat a regression in any metric at p75 as a release-blocking defect for the affected route unless the owner accepts it in writing.

### Budgets

Set budgets per route type, record them in the repository, and fail CI when they are exceeded. Starting points, to be tightened with data:

| Resource | Starting budget (compressed transfer) |
| --- | --- |
| JavaScript on initial load | 170 KB or less for content routes; 300 KB or less for application routes |
| CSS on initial load | 60 KB or less |
| Largest image on a route | sized to its display size; modern format; 200 KB or less typical |
| Third-party scripts | Each needs an owner, a reason, and a measured cost |

Enforce with a bundle analyzer or size-limit check in CI and Lighthouse CI or equivalent lab checks on key routes. Lab scores vary; compare against a stored baseline and allow a tolerance.

### Images, fonts, and media

- Provide `width` and `height` (or `aspect-ratio`) for every image and video to prevent layout shift.
- Serve responsive images with `srcset` and `sizes`, in AVIF or WebP with a fallback where needed. Use SVG for icons and logos.
- Do not lazy-load the LCP image. Give it `fetchpriority="high"` and preload it if it is discovered late. Lazy-load below-the-fold images with `loading="lazy"`.
- Self-host fonts, subset them, use `font-display: swap` or `optional`, preload only the one or two critical files, and match fallback metrics (`size-adjust`) to limit shift.
- Provide `alt` text per [accessibility](accessibility-and-semantic-html.md); decorative images use empty `alt`.

### JavaScript and CSS

- Split code by route and by rarely used feature (dynamic `import()`). Do not split so finely that waterfalls appear.
- Avoid long tasks: break up work over 50 ms, move heavy computation to a Web Worker, yield to the main thread between chunks, and debounce input handlers.
- Keep render work cheap: avoid unnecessary re-renders, virtualize long lists, and memoize only where profiling shows a benefit.
- Remove unused code and polyfills; target the browsers in the [support policy](responsive-design-and-browser-compatibility.md). Prefer platform features over libraries.
- Inline only critical CSS where measured to help; otherwise serve one cacheable stylesheet. Avoid blocking third-party CSS.

### Caching and delivery

- Fingerprint static assets (content hash in the file name) and serve them with `Cache-Control: public, max-age=31536000, immutable`.
- Serve HTML with short or revalidated caching; use `ETag` or `Last-Modified`.
- Use HTTP/2 or HTTP/3, Brotli or gzip compression, and a CDN. Set `Content-Type` correctly and send `X-Content-Type-Options: nosniff`.
- Preconnect only to origins used on the critical path; remove unused hints.

### Measure continuously

- Lab: Lighthouse or WebPageTest on key routes in CI with budgets. Field: RUM at p75 with alerts.
- Profile before optimizing. Record the change and the before and after number in the pull request.

## Recommended practices

- Use the framework's built-in image, font, and script components where they exist and are configured to the rules above.
- Put the loading, empty, and error states (see [forms and UI states](forms-and-ui-states.md)) in the first response where possible, so content never jumps in unannounced.
- Test on a mid-range mobile device profile with throttled CPU and network, not only a developer laptop.

## Implementation examples

A budget check that fails the build when a bundle grows past its limit (using `size-limit`):

```json
{
  "size-limit": [
    { "path": "dist/assets/index-*.js", "limit": "170 kB", "gzip": true },
    { "path": "dist/assets/index-*.css", "limit": "60 kB", "gzip": true }
  ]
}
```

A reserved-space image that cannot shift the layout:

```html
<img src="/img/hero-800.avif"
     srcset="/img/hero-480.avif 480w, /img/hero-800.avif 800w, /img/hero-1600.avif 1600w"
     sizes="(min-width: 60rem) 50rem, 100vw"
     width="1600" height="900" alt="A team reviewing a dashboard"
     fetchpriority="high" decoding="async">
```

Reporting real-user metrics:

```js
import { onCLS, onINP, onLCP } from "web-vitals";
const send = (m) => navigator.sendBeacon("/rum", JSON.stringify({ n: m.name, v: m.value, id: m.id, route: location.pathname }));
onCLS(send); onINP(send); onLCP(send);
```

The [frontend example](../examples/frontend-a11y/README.md) ships an app whose scripts and styles are small, external, and cacheable; it does not claim a Lighthouse score, and a budget check should be added to your own pipeline.

## Anti-patterns

- Optimizing from a lab score alone, with no field data.
- Lazy-loading the hero image, or shipping images without dimensions.
- Client-rendering a content page that could be static.
- Adding a library for a few lines of code; keeping a polyfill for browsers outside the support policy.
- Caching personalized responses in a shared cache.
- Suppressing hydration warnings.
- Blocking the main thread with synchronous parsing or large JSON handling on load.
- Loading third-party tags without owner, budget, or removal date.

## Security considerations

- Third-party scripts run with full page privileges and are also a performance cost; follow [frontend security](frontend-security.md).
- Use Subresource Integrity for static third-party files that must be loaded from a CDN.
- Do not cache responses that contain secrets or personal data in shared or public caches.

## Performance considerations

This whole page is the performance standard. The most effective levers, in order, are: send less JavaScript, send HTML with content, size images correctly, avoid layout shift, and keep the main thread free.

## Testing requirements

- CI fails on bundle budget breaches and on Lighthouse regressions beyond tolerance for key routes.
- A test confirms critical content is present in the initial HTML for routes that must work without JavaScript.
- Hydration tests (or console-error checks in end-to-end runs) fail on mismatch warnings.
- RUM dashboards and alerts exist for LCP, INP, and CLS at p75.

## AI agent instructions

Do not add a dependency, third-party script, or large asset without stating its size and purpose. Give every image dimensions, avoid lazy-loading the LCP image, keep the first render deterministic, and split code by route. State the metric you expect the change to affect and how it was measured. Never claim a performance improvement without a measurement.

## Verification checklist

- [ ] Rendering strategy chosen and documented per route type.
- [ ] No hydration mismatch warnings; first render deterministic.
- [ ] LCP, INP, and CLS measured in the field at p75 and within targets, or exceptions recorded.
- [ ] Budgets recorded and enforced in CI.
- [ ] Images sized, responsive, and in modern formats; LCP image not lazy-loaded.
- [ ] Static assets fingerprinted and cached immutably; HTML revalidated; compression on.
- [ ] Third-party scripts each have an owner, a reason, and a measured cost.

## References

- [web.dev: Core Web Vitals thresholds](https://web.dev/articles/vitals); checked 2026-12-07.
- [web.dev: Optimize Interaction to Next Paint](https://web.dev/articles/optimize-inp).
- [web.dev: Optimize Largest Contentful Paint](https://web.dev/articles/optimize-lcp) and [Cumulative Layout Shift](https://web.dev/articles/optimize-cls).
- [MDN: Lazy loading](https://developer.mozilla.org/docs/Web/Performance/Guides/Lazy_loading) and [Responsive images](https://developer.mozilla.org/docs/Web/HTML/Guides/Responsive_images).
- [MDN: HTTP caching](https://developer.mozilla.org/docs/Web/HTTP/Guides/Caching).
- [web-vitals library](https://github.com/GoogleChrome/web-vitals).
- Executable evidence: [frontend examples](../examples/frontend-a11y/README.md).

## Last reviewed

2026-12-07
