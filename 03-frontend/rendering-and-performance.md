---
id: frontend.rendering-and-performance
status: draft
owner: Frontend Standards Maintainer
last_reviewed: 2026-12-08
next_review: 2027-06-08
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

Enforce with a budget check in CI (a script over the built files, `size-limit`, or the bundler's own limits) and Lighthouse CI or equivalent lab checks on key routes. Measure JavaScript and CSS compressed, as they are transferred, and fail on an unknown route type instead of skipping it. Lab scores vary; assert on audits that pass or fail and on wide margins, or compare against a stored baseline with a tolerance. Use the tool's complete configuration for a device class (in Lighthouse, `desktop-config.js` for desktop), not a single setting such as the form factor, and print the metrics when a score check fails.

### Images, fonts, and media

- Provide `width` and `height` (or `aspect-ratio`) for every image and video to prevent layout shift.
- Serve responsive images with `srcset` and `sizes`, in AVIF or WebP with a fallback where needed. Use SVG for icons and logos.
- Do not lazy-load the LCP image. Give it `fetchpriority="high"` and preload it if it is discovered late. Lazy-load below-the-fold images with `loading="lazy"`, and test that they are not requested until the user scrolls: an eager image still passes every load-time metric.
- Self-host fonts, subset them, use `font-display: swap` or `optional`, preload only the one or two critical files, and match fallback metrics (`size-adjust`) to limit shift.
- Provide `alt` text per [accessibility](accessibility-and-semantic-html.md); decorative images use empty `alt`.

### JavaScript and CSS

- Split code by route and by rarely used feature (dynamic `import()`). Do not split so finely that waterfalls appear.
- Avoid long tasks: break up work over 50 ms, move heavy computation to a Web Worker, yield to the main thread between chunks (`scheduler.yield()` where supported, otherwise `setTimeout`), and debounce input handlers.
- Show feedback for an interaction before doing its work: update the UI, yield so the browser can paint, then work. Yielding after the work keeps INP low but leaves the user without a response until it ends, so test what the user sees, not only the metric.
- Keep render work cheap: avoid unnecessary re-renders, virtualize long lists, and memoize only where profiling shows a benefit.
- Remove unused code and polyfills; target the browsers in the [support policy](responsive-design-and-browser-compatibility.md). Prefer platform features over libraries.
- Inline only critical CSS where measured to help; otherwise serve one cacheable stylesheet. Avoid blocking third-party CSS. Inline styles need `'unsafe-inline'`, a hash, or a nonce in `style-src`, so under a strict [Content Security Policy](frontend-security.md) one small external stylesheet, which Lighthouse still reports as render-blocking, is often the right trade.

### Caching and delivery

- Fingerprint static assets (content hash in the file name) and serve them with `Cache-Control: public, max-age=31536000, immutable`.
- Serve HTML with short or revalidated caching; use `ETag` or `Last-Modified`.
- Use HTTP/2 or HTTP/3, Brotli or gzip compression, and a CDN. Set `Content-Type` correctly and send `X-Content-Type-Options: nosniff`.
- Preconnect only to origins used on the critical path; remove unused hints.

### Measure continuously

- Lab: Lighthouse or WebPageTest on key routes in CI with budgets. Field: RUM at p75 with alerts. Lab results show causes; only field data shows whether users meet the thresholds.
- In browser tests that read INP with `web-vitals`, poll for the value: the event timing entry is delivered after the next frame and an idle period, not straight after the click.
- Profile before optimizing. Record the change and the before and after number in the pull request.

## Recommended practices

- Use the framework's built-in image, font, and script components where they exist and are configured to the rules above.
- Put the loading, empty, and error states (see [forms and UI states](forms-and-ui-states.md)) in the first response where possible, so content never jumps in unannounced.
- Test on a mid-range mobile device profile with throttled CPU and network, not only a developer laptop.

## Implementation examples

Budgets per route type, recorded in the repository and checked by a script that measures JavaScript and CSS gzip-compressed and exits 1 on any excess (from [`examples/frontend-performance`](../examples/frontend-performance/README.md)):

```json
{
  "routes": {
    "good": {
      "type": "content",
      "javascript": ["static/app.js"],
      "css": ["static/styles.css"],
      "images": ["static/hero-1200.avif", "static/hero-1200.webp"]
    }
  },
  "limits": {
    "content": { "javascriptKb": 170, "cssKb": 60, "largestImageKb": 200 },
    "application": { "javascriptKb": 300, "cssKb": 60, "largestImageKb": 200 }
  }
}
```

An interaction that gives feedback first, then does its work in chunks so the next paint is never held back for long:

```js
const yieldToMain = () =>
  globalThis.scheduler?.yield ? globalThis.scheduler.yield() : new Promise((r) => setTimeout(r, 0));

button.addEventListener("click", async () => {
  status.textContent = "Filtering…";
  await yieldToMain();               // let the browser paint the feedback
  for (const chunk of chunks) {
    work(chunk);                     // each chunk well under 50 ms
    await yieldToMain();
  }
  status.textContent = "Filtered.";
});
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

## Evidence

[`examples/frontend-performance`](../examples/frontend-performance/README.md) serves a good page and pages with one known problem each, and measures them with `web-vitals` 6.2.3 in Chromium, Lighthouse 13.7.0, and the budget check above; 15 tests run in CI. On 2026-12-08:

- The good page had its hero as the LCP element, LCP under 2.5 s with the CPU slowed four times, and CLS under 0.01. With Lighthouse's desktop configuration it scored 1.0; with mobile throttling and desktop scoring it scored 0.94 with a 117 KB PNG hero and 0.99 with AVIF and WebP sources (3.4 KB and 5.4 KB).
- A late image without dimensions gave CLS above 0.1; the same image with `width` and `height` gave under 0.01. The shift only showed once real content sat below the image: with one paragraph, CLS was 0.019.
- A lazy-loaded hero failed Lighthouse's LCP discovery insight, and a synchronous script in `<head>` was reported as render-blocking, with an estimated 250 ms cost.
- Setting only `formFactor: "desktop"` kept Lighthouse's mobile throttling while scoring against desktop thresholds. The same good page scored 0.94 locally and 0.64 on a GitHub runner, which failed the first CI run. The tests now use Lighthouse's desktop configuration.
- 300 ms of work in one click handler gave an INP of about 300 ms; the same work after feedback, in six chunks, stayed within 200 ms.
- Of 15 deliberate bugs, the first run caught 13. The two survivors, an eagerly loaded below-the-fold image and feedback moved after the work, led to the lazy-loading and feedback rules above.

These are lab measurements in one Chromium build; they show causes but are not field data. Hydration and server rendering are covered by the [Next.js](../examples/nextjs/README.md) and [SvelteKit](../examples/sveltekit/README.md) examples, and small external, cacheable assets by the [frontend accessibility example](../examples/frontend-a11y/README.md). The thresholds and budgets above are starting points, not measured results.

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
- Browser tests check each fix against a page with the problem: the bad case must fail the same assertion the good case passes (for example, CLS above 0.1 without dimensions and under 0.01 with them).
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

- [web.dev: Core Web Vitals thresholds](https://web.dev/articles/vitals); checked 2026-12-08.
- [web.dev: Optimize Interaction to Next Paint](https://web.dev/articles/optimize-inp).
- [web.dev: Optimize Largest Contentful Paint](https://web.dev/articles/optimize-lcp) and [Cumulative Layout Shift](https://web.dev/articles/optimize-cls).
- [MDN: Lazy loading](https://developer.mozilla.org/docs/Web/Performance/Guides/Lazy_loading) and [Responsive images](https://developer.mozilla.org/docs/Web/HTML/Guides/Responsive_images).
- [MDN: HTTP caching](https://developer.mozilla.org/docs/Web/HTTP/Guides/Caching).
- [web-vitals library](https://github.com/GoogleChrome/web-vitals); version 6.2.3 tested.
- [Lighthouse](https://developer.chrome.com/docs/lighthouse/overview); version 13.7.0 tested, which reports LCP discovery, image delivery and render-blocking requests as insight audits.
- [MDN: Scheduler.yield()](https://developer.mozilla.org/docs/Web/API/Scheduler/yield).
- Executable evidence: [frontend performance example](../examples/frontend-performance/README.md) and [frontend examples](../examples/frontend-a11y/README.md).

## Last reviewed

2026-12-08
