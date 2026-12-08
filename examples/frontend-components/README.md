# Frontend components example

Executable evidence for [component architecture and design systems](../../03-frontend/component-architecture-and-design-systems.md). A small design system (tokens and five React components) and two feature folders that use it, with checks for the rules the standard sets: tokens as the single source of colours and sizes, contrast for every colour pair in every theme, dependency direction between layers, accessible component contracts, and a gallery page tested in Chromium.

## What it contains

| Path | What it is |
| --- | --- |
| `tokens/*.tokens.json` | Design tokens in the Design Tokens Format Module 2025.10: a palette and scales (`base`), and three themes (`light`, `dark`, `contrast`) whose colour roles (`text`, `action`, `border`, `focus`, …) reference the palette. |
| `tokens/contrast-pairs.json` | Every foreground and background pair the components use, with its WCAG minimum (4.5:1 for text, 3:1 for borders and focus indicators). |
| `scripts/build-tokens.mjs` | Validates the tokens (references, loops, types, names, units, hex fallbacks, translucency, the same roles in every theme), checks every pair in every theme, and writes `src/ui/tokens.css`. Only roles and scales become custom properties; the palette stays private. Dark applies by `prefers-color-scheme` or `data-theme="dark"`; more contrast is declared after dark, so it wins when a user asks for both. |
| `scripts/check-css.mjs` | Fails on raw colours, raw lengths in spacing, radius and font-size properties, `var()` names that no token defines, and `!important` in component styles. |
| `src/ui/` | The design system: `Button` (one `variant` prop, `type="button"` by default), `TextField` (label, hint and error wired with `aria-describedby`), `Tabs` (compound component following the WAI-ARIA tabs pattern, controlled or uncontrolled), `Dialog` (native `<dialog>` with `showModal()`), `ExternalLink` (http and https only, `rel="noopener noreferrer"`, new-tab text), and one public `index.ts`. |
| `src/features/projects`, `src/features/billing` | A container (`ProjectList`: loading, error with retry, empty) and a presentational card; billing uses projects through its index only. |
| `eslint.config.js` | Boundary rules: `src/ui` may not import features; a feature imports another feature and the design system through their indexes; `dangerouslySetInnerHTML` is refused. |
| `src/gallery.tsx` | A page that renders every component in its states; `?theme=` picks a theme. |

## What the tests check

64 test cases.

| Test file | Checks |
| --- | --- |
| `tests/tokens.test.ts` (16) | The committed tokens are valid and `tokens.css` matches the build; every pair passes in every theme; the palette is not exported; the theme order; the contrast formula at known points; a role that fails in one theme only; the 3:1 minimum for non-text; and each validation error. |
| `tests/css.test.ts` (8) | The example's stylesheets pass; raw colours in multi-line rules, one-line rules and `@media` blocks; raw lengths; a misspelt token; `!important`; system colours and `color-mix()` over a token are allowed. |
| `tests/boundaries.test.ts` (5) | The source lints clean; ESLint refuses a feature import from `src/ui`, a deep import into another feature or into `src/ui`, and raw HTML. |
| `tests/components.test.tsx` (22, Vitest, jsdom, Testing Library) | Button default type, variant class, ref and attribute forwarding; TextField names, descriptions in order, a caller's id and `aria-describedby`, distinct generated ids; Tabs roles and links, one tab stop, arrow keys with wrapping and disabled tabs skipped, Home and End, controlled mode, a tab outside `<Tabs>`; ExternalLink schemes; ProjectList states, retry, an older failing load after a newer success, and abort on unmount. |
| `tests/e2e/gallery.spec.mjs` (13, Playwright with axe-core in Chromium, against the production build) | No WCAG 2.2 A and AA violations in each theme, including the error field, another tab and the open dialog; components draw with the theme's tokens; preferences choose the theme and more contrast wins over dark; tabs by keyboard; the dialog moves focus in, makes the page inert, closes on Escape and on each action, and returns focus; link names and a refused `javascript:` URL; borders and focus outlines in forced colours; 44 by 44 pixel targets and no horizontal scroll at 320 pixels. |

## Run it

Node.js 22.18 or newer and Google Chrome.

```bash
cd examples/frontend-components
npm ci
npm audit
npm test   # tokens, CSS check, type check, lint, unit tests, build, browser tests
```

Set `PW_EXECUTABLE_PATH` to use another Chromium build, and `PW_NO_SANDBOX=1` when running as root in a container. After changing a token file, run `npm run tokens` and commit the regenerated `src/ui/tokens.css`.

## Recorded result

On 2026-12-08 in a Linux container with Node.js 22.23.5, React 19.3.1, TypeScript 6.0.3, ESLint 10.16.0 with typescript-eslint 8.75.0, Vitest 5.1.2, Vite 8.4.2, and Playwright 1.65.2 with axe-core 4.14.1 on Chromium build 1243, all 64 test cases passed and `npm audit` reported no vulnerabilities. The gallery's JavaScript is 70.8 KB compressed, almost all of it React; its CSS is 1.2 KB.

Findings from writing the tests:

- **typescript-eslint 8.75.0 accepts TypeScript `>=4.8.4 <6.1.0`**, so this example uses TypeScript 6.0.3, not the TypeScript 7 used by other examples. Its `tseslint.config()` helper is deprecated in favour of ESLint's `defineConfig()`.
- **The first CSS checker missed one-line rules.** It read declarations line by line, so `.dialog::backdrop { background: rgb(0 0 0 / 0.5); }` passed. It now reads declaration blocks, and the backdrop uses a `scrim` role token.
- **Four tabs overflowed a 320 pixel screen** (the last tab ended at 404 pixels). The tab list now wraps.
- **The build rewrites token values** (`#ffffff` becomes `#fff`), so browser tests compare the colour a token computes to, not its text.
- **Accessible names differ between jsdom and Chromium.** dom-accessibility-api computed "Docs(opens in a new tab)" for a link whose hidden text starts with a space; Chromium computes "Docs (opens in a new tab)". The unit test accepts both; the browser test checks the exact name.
- **A translucent token has no single contrast ratio**, so the token build refuses alpha below 1; the dialog backdrop mixes the opaque `scrim` role with transparency in CSS instead.

Forty deliberate bugs were run against the components, token build, CSS check, ESLint rules and styles. The first run caught 38. The two survivors led to stronger tests: controlled tabs that ignored their `value` (the test checked the parent's text, not the selected tab), and a failing load that overwrote a newer result (the test only unmounted). Both were then caught.

## Limits

- One theme mechanism (custom properties) and one framework (React). No component workshop such as Storybook, and no pixel-comparison visual regression: screenshots differ between the local Chromium build and CI's Chrome, so baselines would need one pinned rendering environment.
- Chromium only; no Firefox, WebKit or screen reader.
- The design system is a folder, not a versioned package, so publishing, semantic versioning and deprecation are described in the standard but not exercised.
- Contrast is checked for declared pairs only; a component that uses an undeclared pair is caught only if axe finds it on the gallery.
