# Frontend performance example

Executable evidence for [rendering and performance](../../03-frontend/rendering-and-performance.md). A small Node server serves five pages: a good page, and pages with one known problem each (an image without dimensions that arrives late, a lazy-loaded hero behind a synchronous script, and a click handler that blocks). The tests measure them three ways: the `web-vitals` library in Chromium, Lighthouse 13 audits, and a bundle budget check.

## What it contains

| File | What it does |
| --- | --- |
| `pages/good.html` | A hero image in a `<picture>` with AVIF and WebP `srcset` sources, `width` and `height`, and `fetchpriority="high"`; a deferred script; a lazy image below the fold; an interaction that shows feedback, then does its work in chunks with `scheduler.yield()`. |
| `pages/unsized.html` | The hero without `width` and `height`, delayed by 400 ms, above a block of text. |
| `pages/lazy-hero.html` | The hero with `loading="lazy"` and a synchronous script in `<head>` that runs for 150 ms. |
| `pages/blocking.html`, `pages/yielding.html` | The same 300 ms of work in a click handler: all at once, or after feedback in six chunks. |
| `static/app.js` | The interaction code. |
| `budgets.json`, `scripts/check-budgets.mjs` | Budgets per route type (content: 170 KB JavaScript and 60 KB CSS compressed, largest image 200 KB) and a check that exits 1 when a route goes over. |
| `server.mjs` | Serves the pages; `?delay=ms` on a static file holds it back. |

## What the tests check

15 test cases.

| Test file | Checks |
| --- | --- |
| `tests/vitals.spec.mjs` (6, Playwright with `web-vitals` 6.2.3) | The good page: the hero is the LCP element, LCP under 2.5 s with the CPU slowed 4x, CLS under 0.01. The unsized late image: CLS above 0.1; the same image with `width` and `height`: under 0.01. The blocking handler: INP above 200 ms; the yielding handler: INP within 200 ms, with "Filtering…" shown before "Filtered.". The below-the-fold image is not requested until the user scrolls. |
| `tests/lighthouse.test.mjs` (4, `node --test`) | Lighthouse 13.7.0, desktop, simulated throttling. The good page scores at least 0.9 and passes `unsized-images`, `lcp-discovery-insight` and `image-delivery-insight`, with CLS under 0.01 and no blocking time. The unsized image is flagged. The lazy hero fails `lcp-discovery-insight`, and the synchronous script is flagged as render-blocking with an estimated cost at least 300 ms above the good page's. The good page's one small stylesheet still counts as render-blocking. |
| `tests/budgets.test.mjs` (5) | The example's routes are within budget; sizes are measured compressed; each kind of excess is reported with the route and the numbers; an unknown route type is a failure; the command exits 1 so CI fails. |

## Run it

Node.js 22.19 or newer and Google Chrome.

```bash
cd examples/frontend-performance
npm ci
npm audit
npm test     # budgets, then Lighthouse and budget tests, then the browser tests
```

Set `PW_EXECUTABLE_PATH` (Playwright) or `CHROME_PATH` (Lighthouse) to use another Chromium build, and `PW_NO_SANDBOX=1` when running as root in a container.

## Recorded result

On 2026-12-08 in a Linux container with Node.js 22.23.5, Playwright 1.65.2 on Chromium build 1243, Lighthouse 13.7.0 and `web-vitals` 6.2.3, all 15 test cases passed and `npm audit` reported no vulnerabilities. Lighthouse scored the good page 0.94 while its hero was a 117 KB PNG; with AVIF and WebP sources (3.4 KB and 5.4 KB at 1200 px) it scored 0.99 and the image delivery insight passed. The blocking handler gave an INP of about 300 ms.

Findings from writing the tests:

- **Event timing arrives late.** INP was not reported 100 ms after the click; the event timing entry is delivered after the next frame and an idle period, so the tests poll for it.
- **The `web-vitals` IIFE build is not exported and its global is not set by an init script.** The test reads the file by path and assigns `window.webVitals` itself.
- **One external stylesheet is still render-blocking to Lighthouse** (an estimated 130 ms on the good page). Inlining it would need `'unsafe-inline'` or a hash in `style-src`; the example keeps a strict-CSP-friendly external stylesheet and accepts the cost.
- **A small CLS needs a big shift.** With only one paragraph below the late image, CLS was 0.019; the shift score depends on how much content moves, so the page needed real content below the hero before the problem showed.

Fifteen deliberate bugs were run. The first run caught 13. The two survivors led to new tests: the below-the-fold image loaded eagerly, and the feedback message moved after the work (INP stayed low, but the user saw nothing until the work ended). Both were then caught.

## Limits

- Lab measurements only, in one Chromium build on one machine; there is no field data (RUM), which is what the Core Web Vitals thresholds are defined on.
- No framework: hydration, streaming and server rendering are covered by the [Next.js](../nextjs/README.md) and [SvelteKit](../sveltekit/README.md) examples, not measured here.
- Lighthouse scores vary between runs; the tests rely on audits that pass or fail and on wide margins.
- No fonts, third-party scripts or CDN.
