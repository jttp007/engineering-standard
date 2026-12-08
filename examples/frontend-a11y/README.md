# Frontend accessibility, forms, and security examples

Executable evidence for the [frontend standards](../../03-frontend/frontend-baseline.md). A small dependency-free Node server renders a progressively enhanced signup form, a welcome page with a redirect guard, a list page with loading, empty, error, and success states, and two deliberate fixtures. Tests drive it in real Chrome.

## What is covered

| Area | Evidence |
| --- | --- |
| Automated WCAG 2.2 A/AA checks | axe-core through `@axe-core/playwright` on every page and on the error state; a deliberately bad fixture proves the check can fail. |
| Limits of automation | A test documents that axe does not flag placeholder-only labels, so manual review stays required. |
| Structure and keyboard | One `h1`, a `main` landmark, page titles, skip link as first tab stop, keyboard-only completion, visible focus, 24 px targets. |
| Forms | Error summary with focus move, field links via `aria-describedby`, entered values kept, no-JavaScript validation, pending state, network failure message, server-side validation when browser checks are bypassed, body size and type limits. |
| UI states | Distinct, announced loading, empty, error, and success presentations. |
| Reflow and spacing | No horizontal scrolling at 320, 768, and 1280 px; 200% text size and WCAG text-spacing overrides; a wide table scrolls inside a labelled, focusable region at 320 px, and the arrow keys scroll it. |
| User preferences and media | The viewport allows zoom; `color-scheme: light dark`; a dark theme from the same tokens that passes axe, contrast included, on every page and state; reduced motion removes transitions; `prefers-contrast: more` thickens borders and darkens hints; in forced colours the focus outline is `Highlight` and disabled buttons `GrayText`; print hides navigation and controls and shows link targets. |
| Touch and direction | On a 320 px touch screen, controls are at least 24 by 24 px and the primary button at least 44 px high, and tapping a label focuses its field; with `dir="rtl"` logical properties move the caption and skip link to the right. |
| Security | CSP and related headers, inline script blocked by CSP, markup payloads inert, attribute injection neutralized, four open-redirect forms refused. |
| React | Vitest, jsdom, Testing Library, and axe tests for a controlled form (4 tests). |
| Unit | `escapeHtml`, `safeRedirect`, `validateSignup` (3 tests). |

## Run it

Requires Node.js 22 or newer and Google Chrome (Playwright uses the installed `chrome` channel).

```bash
cd examples/frontend-a11y
npm ci
npm test            # unit, then real-browser, then React tests
```

If you run as root in a container, set `PW_NO_SANDBOX=1` so Chrome starts without its sandbox. Do that only in disposable environments. Set `PW_EXECUTABLE_PATH` to use another Chromium build instead of the installed Chrome.

Individual suites: `npm run test:unit`, `npm run test:e2e`, `npm run test:react`.

## Recorded result

On 2026-12-07 all 40 tests passed (3 unit, 33 real-browser in Chrome, 4 React) with Playwright 1.65.2, axe-core 4.14.1, React 19.3.1, Vitest 5.1.2, and jsdom 31.0.1. Mutation checks were run by hand: removing the error-summary focus, the output encoding, the redirect guard, and the CSP header each made at least one test fail.

On 2026-12-08, after the responsive and preference tests were added, all 51 tests passed (3 unit, 44 real-browser, 4 React) on Chromium build 1243 with the same versions. Sixteen deliberate bugs were run against the new tests: the first run caught 14. The two survivors removed the forced-colours rules for focus outlines and disabled buttons; Chrome already maps those to `Highlight` and `GrayText`, so the rules were deleted and a test now checks that the page does not opt out with `forced-color-adjust: none`. The final run caught all 15.

## Limits

- Automated tools find only part of the accessibility problems. Keyboard, screen reader, zoom, and content reviews are still required before claiming conformance.
- Only Chrome is exercised, and preferences are emulated (`emulateMedia`), not set in an operating system. Run the same specs on Firefox and WebKit and on real devices for a production adoption.
- jsdom cannot compute layout or contrast; those checks run in the real browser suite.
- This is a teaching and verification fixture, not an application template. There is no authentication or persistence here; the framework examples ([Next.js](../nextjs/README.md), [SvelteKit](../sveltekit/README.md), [Vue](../vue/README.md), [Angular](../angular/README.md)) cover those.
- The signup endpoint does not store anything.

## Layout

```text
src/        server, HTML templates, validation, encoding, redirect guard
public/     enhancement script, stylesheets, logo
react/      React form component
tests/      unit, e2e (Playwright), react (Vitest)
```
