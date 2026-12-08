---
id: frontend.responsive-design-and-browser-compatibility
status: draft
owner: Frontend Standards Maintainer
last_reviewed: 2026-12-08
next_review: 2027-06-08
---
# Responsive design and browser compatibility

## Objective

Make every interface usable across screen sizes, input methods, user preferences, and the browsers the product commits to support, and prove it with a written support policy and a test matrix.

## Scope

Covers responsive layout, reflow, container queries, user preference media features, touch and pointer input, internationalization-ready layout, browser support policy, feature detection, progressive enhancement, and the cross-browser test matrix. Accessibility rules are in [accessibility](accessibility-and-semantic-html.md); styling architecture is in [component architecture](component-architecture-and-design-systems.md).

## Engineering principles

- **Content first, then enhance.** Start with a sound HTML document that works everywhere, then add layout and behavior for capable browsers.
- **Design for ranges, not devices.** Breakpoints follow where the content breaks, not the width of a particular phone.
- **Support is a decision, not an accident.** Write down which browsers you support and test those.
- **Detect features, not browsers.** User-agent sniffing is brittle and is not a compatibility strategy.

## Requirements

### Responsive layout

- Include `<meta name="viewport" content="width=device-width, initial-scale=1">`. Never disable user zoom (`user-scalable=no`, `maximum-scale=1`).
- Build mobile-first: base styles for the narrowest layout, then widen with `min-width` queries in `rem` or `em` so layout follows the user's text size.
- Use fluid layout primitives (Grid, Flexbox, `minmax()`, `clamp()`, `gap`) and relative units. Avoid fixed widths and heights on text containers.
- Reflow (WCAG 1.4.10): content works at 320 CSS px wide (400% zoom of a 1280 px window) without two-dimensional scrolling, except for content that needs it such as data tables, maps, and code. Give those regions their own scroll container with a keyboard-focusable wrapper.
- Support text resizing to 200% and the text-spacing overrides in WCAG 1.4.12 without clipped or overlapping content.
- Use container queries (`@container`) for components that live in variable-width slots, and viewport queries for page-level layout.
- Use logical properties (`margin-inline`, `padding-block`, `inset-inline-start`) so layouts mirror correctly for right-to-left languages. Avoid text in images, and allow 30-40% longer strings for translation.
- Images and media never overflow: `max-inline-size: 100%`, `height: auto`, and set intrinsic dimensions (see [performance](rendering-and-performance.md)).
- Tables: keep real table semantics. On narrow screens, scroll the table within a labelled, focusable region (`role="region"`, `aria-labelledby` the caption, `tabindex="0"`) rather than converting rows to unlabeled blocks. The example's test widens the cells at 320 px and checks that the region scrolls, the page does not, and the arrow keys scroll the region.

### Input and interaction

- Touch targets are at least 24 by 24 CSS px (WCAG 2.2 AA, 2.5.8) and should be 44 by 44 for primary actions. Leave spacing between adjacent targets.
- Do not depend on hover. Anything revealed on hover must also appear on focus and be reachable by touch.
- Support mouse, touch, pen, and keyboard through pointer events or plain click handlers. Do not branch on "is mobile".
- Use `@media (hover: hover) and (pointer: fine)` to add hover refinements only.
- Respect `env(safe-area-inset-*)` for notched devices when using full-bleed layouts, and use `dvh`/`svh` units instead of `100vh` for full-height areas on mobile.

### User preferences

Honor these media features and test them:

| Feature | Behavior |
| --- | --- |
| `prefers-reduced-motion: reduce` | Remove or reduce non-essential animation, parallax, and auto-play. |
| `prefers-color-scheme` | Provide a dark theme from role-named design tokens, and set `color-scheme: light dark`. Keep contrast at 4.5:1 for text in both, and run the accessibility scan in each scheme (tested on every page and state of the example). |
| `prefers-contrast: more` | Increase borders and contrast where it helps. |
| `forced-colors: active` | Do not fight forced colors: no `forced-color-adjust: none` on controls or focus styles, and no `background-image` for meaning. Keep real borders (`solid`, not `transparent` tricks) on controls. In Chrome the focus outline already becomes `Highlight` and disabled buttons `GrayText` without extra rules (tested). |
| `prefers-reduced-data` | Optional; treat as a hint only, as support is limited. |
| Print | Provide a print stylesheet for content pages (hide navigation, show URLs for links where useful). |

### Browser support policy

Every product records a support policy in its repository, for example:

- **Evergreen tier:** the latest two stable versions of Chrome, Edge, Firefox, and Safari (desktop), and the current and previous major Safari on iOS and Chrome on Android. Fully supported and tested.
- **Extended tier:** versions covering a chosen share of real traffic (for example 95-98% by analytics, or a Browserslist query such as `defaults and fully supports es6-module`). Supported by the core experience; bug fixes only for blocking defects.
- **Unsupported:** everything else receives the working HTML baseline where practical, and a clear message when a required capability is missing.

Rules:

- Express the policy as a Browserslist query in the repository and use it for build targets, autoprefixing, and lint rules (`eslint-plugin-compat`, `stylelint-no-unsupported-browser-features`).
- Review the policy at least every 6 months against analytics and the end-of-life dates of browsers and operating systems.
- Check feature support on [MDN browser compatibility data](https://developer.mozilla.org/docs/Web/CSS) or [caniuse](https://caniuse.com/) before adopting a new platform feature, and record the decision.
- Prefer features marked **Baseline** (widely available across current major browsers) for production use; treat newly available features as progressive enhancements with a fallback.

### Progressive enhancement and graceful degradation

- Ship meaningful HTML and working links and forms without JavaScript wherever the product allows; the [example](../examples/frontend-a11y/README.md) submits a form without JavaScript and enhances it when scripts run.
- Wrap newer CSS in `@supports` or rely on cascading fallbacks (declare the older value first). Use `@layer` to keep fallbacks predictable.
- Detect JavaScript APIs (`'IntersectionObserver' in window`) and degrade, rather than inspecting the user agent.
- Do not add polyfills for browsers outside the support policy. Load needed polyfills conditionally and from your own origin.
- Catch capability gaps early: a failing feature test should show an explanatory, accessible message, not a blank page.

### Test matrix

| Dimension | Minimum coverage |
| --- | --- |
| Browsers | Chromium, Firefox, WebKit (Playwright projects) in CI; real Safari on iOS and Chrome on Android on a schedule or before release. |
| Viewports | 320, 768, and 1280 CSS px wide at minimum; plus landscape phone height. |
| Zoom and text size | 200% text size and 400% zoom (320 px equivalent). |
| Input | Keyboard only, touch emulation, and a screen reader pass for key flows (see [accessibility](accessibility-and-semantic-html.md)). |
| Preferences | `reduced-motion`, dark mode, `forced-colors`, high contrast. |
| Network and CPU | Throttled mid-range mobile profile for key routes. |
| Locale | Longest-language pseudo-localization and one right-to-left language. |

## Recommended practices

- Use Playwright projects for Chromium, Firefox, and WebKit and run the same specs on each; run the full matrix nightly and a Chromium subset on each pull request.
- Take visual regression screenshots at the three standard widths for shared components, reviewed by a person.
- Maintain a "known browser differences" list in the repository with links to bug reports.
- Test with real devices for touch, virtual keyboards, and safe areas, which emulation does not fully reproduce.

## Implementation examples

Mobile-first layout with a container query and logical properties:

```css
.card-list { display: grid; gap: 1rem; grid-template-columns: repeat(auto-fit, minmax(min(100%, 16rem), 1fr)); }
.card { container-type: inline-size; padding-inline: 1rem; padding-block: 0.75rem; }
@container (min-width: 28rem) { .card { display: grid; grid-template-columns: 8rem 1fr; gap: 1rem; } }
```

User preferences, condensed from the [example](../examples/frontend-a11y/README.md)'s stylesheet (each rule has a browser test):

```css
:root { --text: #1b1b1b; --bg: #ffffff; --border: #6b6b6b; color-scheme: light dark; }
@media (prefers-color-scheme: dark) { :root { --text: #f2f2f2; --bg: #121212; --border: #9e9e9e; } }
@media (prefers-contrast: more) { :root { --border: var(--text); } input { border-width: 3px; } }
@media (prefers-reduced-motion: reduce) { * { transition: none !important; animation: none !important; } }
@media print { .skip-link, nav, button { display: none !important; } main a[href^="/"]::after { content: " (" attr(href) ")"; } }
.skip-link { position: absolute; inset-inline-start: 0.5rem; }  /* moves to the right in right-to-left text */
.table-scroll { overflow-x: auto; }
```

Playwright projects that run one suite on three engines:

```js
projects: [
  { name: "chromium", use: { ...devices["Desktop Chrome"] } },
  { name: "firefox", use: { ...devices["Desktop Firefox"] } },
  { name: "webkit", use: { ...devices["Desktop Safari"] } },
]
```

The [example](../examples/frontend-a11y/README.md) suite verifies, in Chromium: reflow at 320, 768, and 1280 px with no horizontal scroll, text-spacing overrides, and 200% text size; a table scrolling inside its own region; zoom allowed by the viewport; the dark theme passing axe, contrast included, on every page and state; reduced motion removing transitions; more contrast thickening borders; forced colours keeping system colours; print hiding navigation and showing link targets; touch target sizes on a 320 px touch screen; and logical properties mirroring under `dir="rtl"`. Preferences are emulated with Playwright's `emulateMedia`, not set in an operating system. Fifteen deliberate bugs in those rules were all caught. Firefox, WebKit and real devices are not run; adding them is the next step for a production adoption.

## Anti-patterns

- Disabling zoom, fixing widths in `px`, or locking orientation without a need.
- `forced-color-adjust: none` on controls or focus styles, which removes the user's system colours.
- Hover-only controls and tooltips with essential information.
- Branching on user-agent strings, or "is mobile" flags, instead of feature and capability checks.
- Designing for one device size, then fixing the rest with `!important`.
- Hiding content on mobile that exists on desktop with no equivalent.
- Converting data tables to cards without keeping the relationships available to assistive technology.
- Shipping polyfills and transpilation for browsers nobody supports.
- Claiming "works on all browsers" without a stated policy and matrix.

## Security considerations

- Feature fallbacks must not reduce security: a missing browser capability (for example Trusted Types or SameSite handling differences) must not silently disable a control that the server relies on. See [frontend security](frontend-security.md).
- Do not serve old browsers a weaker content security policy to keep them working.
- Unsupported-browser notices must not load third-party code.

## Performance considerations

A narrower support policy means less transpiled code, fewer polyfills, and smaller bundles. Responsive images and container-aware components avoid sending desktop assets to phones. Measure on throttled mobile profiles, per [rendering and performance](rendering-and-performance.md).

## Testing requirements

- CI runs the shared end-to-end specs on Chromium, Firefox, and WebKit.
- Automated checks at 320, 768, and 1280 CSS px for horizontal overflow and overlap.
- Accessibility scans repeat in dark mode and with reduced motion.
- A browser support policy file and Browserslist config exist and agree with the CI matrix.

## AI agent instructions

Read the repository's support policy before using a new CSS or JavaScript feature, and check its compatibility data. Write mobile-first CSS with relative units and logical properties, provide fallbacks or `@supports` for newer features, and never disable zoom or depend on hover. State which browsers and viewports you tested and which you did not.

## Verification checklist

- [ ] Support policy written, expressed as a Browserslist query, and reviewed in the last 6 months.
- [ ] Viewport meta present, zoom allowed; no horizontal scrolling at 320 CSS px except scoped regions.
- [ ] Layout uses relative units, logical properties, and container queries where components are reused.
- [ ] Touch targets meet size rules; nothing depends on hover.
- [ ] Reduced-motion, dark mode, forced-colors, and print behaviors checked.
- [ ] Specs run on Chromium, Firefox, and WebKit; real-device pass recorded before release.
- [ ] Newer features guarded with `@supports` or feature detection and a working fallback.

## References

- [W3C WCAG 2.2: Reflow (1.4.10)](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html); checked 2026-12-07.
- [W3C WCAG 2.2: Target Size Minimum (2.5.8)](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html).
- [MDN: Responsive design](https://developer.mozilla.org/docs/Learn_web_development/Core/CSS_layout/Responsive_Design) and [CSS container queries](https://developer.mozilla.org/docs/Web/CSS/CSS_containment/Container_queries).
- [MDN: Using media queries for accessibility](https://developer.mozilla.org/docs/Web/CSS/Media_Queries/Using_media_queries_for_accessibility).
- [web.dev: Baseline](https://web.dev/baseline) and [Browserslist](https://github.com/browserslist/browserslist).
- [Playwright: Projects](https://playwright.dev/docs/test-projects) and [emulateMedia](https://playwright.dev/docs/api/class-page#page-emulate-media); checked 2026-12-08.
- [MDN: forced-color-adjust](https://developer.mozilla.org/docs/Web/CSS/forced-color-adjust).
- Executable evidence: [frontend examples](../examples/frontend-a11y/README.md).

## Last reviewed

2026-12-08
