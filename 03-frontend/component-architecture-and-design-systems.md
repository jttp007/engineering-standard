---
id: frontend.component-architecture-and-design-systems
status: draft
owner: Frontend Standards Maintainer
last_reviewed: 2026-12-08
next_review: 2027-06-08
---
# Component architecture and design systems

## Objective

Structure UI code into components and shared design decisions so that interfaces stay consistent, accessible, testable, and cheap to change as the product grows.

## Scope

Covers component boundaries and APIs, composition, design tokens, design systems and component libraries, UX consistency, and when to build, adopt, or fork. State placement is in [state management](state-management-and-data-fetching.md); accessibility rules each component must meet are in [accessibility](accessibility-and-semantic-html.md).

## Engineering principles

- **One decision, one place.** A color, spacing step, or interaction pattern is decided once (a token or a component) and reused.
- **Compose, do not configure endlessly.** Small components with clear responsibilities beat one component with thirty props.
- **Accessibility and states are part of the component's contract**, not the caller's job.
- **Do not build a design system before you need one.** Extract shared components after the third real use, then govern them.

## Requirements

### Component boundaries and APIs

- Separate **presentational components** (render from props, no data fetching, no routing) from **container or route-level code** (fetching, mutations, navigation). Keep business rules in plain functions or services that components call, not inside templates.
- Keep a component's public API small, typed, and stable: explicit props, events or callbacks with typed payloads, slots or children for composition. Prefer composition (`Card`, `Card.Header`) over boolean-flag explosions (`isLarge isPrimary isCompact`).
- Do not leak implementation details (internal class names, DOM structure) as API. Forward native attributes and refs where a wrapped native element should be configurable (`id`, `aria-*`, `data-*`), so the component stays accessible when reused.
- Make components controlled or uncontrolled deliberately and document which; support both for form controls where practical. Test controlled mode by what the component renders after the parent changes the value, not only by the callback.
- Choose safe defaults for native elements: a design-system button defaults to `type="button"` (a plain `<button>` inside a form submits it), and a link that opens a new tab accepts only `http:` and `https:` URLs, sets `rel="noopener noreferrer"`, and says that it opens a new tab.
- Build modals on the native `<dialog>` element with `showModal()`, which makes the rest of the page inert, moves focus in, closes on Escape, and returns focus to the opener. Keep component state in step with the dialog's `close` event, which fires for Escape too.
- Keep side effects out of render. Clean up subscriptions, timers, and listeners, and abort or ignore a load whose result is no longer wanted, so an older failure cannot replace a newer result. Avoid hidden global state.
- Co-locate a component's styles, tests, and stories. Avoid deep cross-imports between feature folders; expose each feature through one public entry point.

### Folder and dependency structure

- Organize by feature or domain first, then by technical type inside it (`features/billing/…`); keep a small shared layer (`ui/`, `lib/`) with no dependency on features. Dependencies point inward: features may use shared UI; shared UI MUST NOT import features.
- Enforce boundaries with lint rules or dependency checks in CI (for example ESLint `no-restricted-imports` patterns), not just convention. Test the rules against small files that must fail: a pattern that stops matching passes every file silently.
- Keep one source for icons, fonts, and images; avoid per-feature copies.

### Design tokens and styling

- Define design tokens for color, typography, spacing, radius, elevation, motion, and breakpoints as the single source of truth (CSS custom properties, or a token pipeline that outputs them). Components reference tokens, never raw values. For token files shared between tools, use the [Design Tokens Format Module](https://www.w3.org/community/reports/design-tokens/CG-FINAL-format-20251028/) (2025.10, the first stable version): `$value`, `$type`, aliases such as `{palette.blue-700}`, and colours as objects with a colour space and components. Generate the CSS from the token files in the build and fail CI when the committed output is out of date.
- Validate tokens when they are built: unknown and circular references, a reference to a token of another type, a hex fallback that disagrees with its components, and a theme that leaves out a role. Keep colour tokens opaque: a translucent colour has no single contrast ratio.
- Name tokens by role (`--color-text-muted`, `--space-4`), not appearance (`--gray-600`) at the component layer, and do not emit the raw palette as custom properties, so components cannot reach it. Provide light, dark, and high-contrast variants through tokens. List every foreground and background pair the components use with its minimum (4.5:1 for text, 3:1 for borders and focus indicators) and check each pair in each theme in CI; a role can pass in one theme and fail in another.
- Let user preferences choose the theme (`prefers-color-scheme`, `prefers-contrast`) unless the user picked one explicitly, and declare more contrast after dark so it wins when both apply.
- Choose one styling approach per application (CSS Modules, utility classes such as Tailwind, CSS-in-JS with zero-runtime extraction, or framework-scoped styles) and apply it consistently. Avoid runtime CSS-in-JS in performance-sensitive paths; it adds JavaScript cost on the main thread.
- Use the cascade deliberately: low specificity, no `!important` except for utilities, no styling by DOM depth. Use cascade layers (`@layer`) to control order between reset, tokens, components, and overrides.
- Check component stylesheets for raw colours and lengths and for `var()` names that no token defines: an unknown custom property falls back silently in the browser. Read whole declaration blocks; a line-by-line check misses one-line rules.
- Support user preferences through CSS: `prefers-color-scheme`, `prefers-reduced-motion`, `prefers-contrast`, and `forced-colors`.

### Design system governance

- A design system has an owner, a versioned package or folder, documentation (usage, accessibility notes, dos and don'ts), and a contribution and deprecation process. Use semantic versioning for a shared package; mark deprecated components and provide migration notes.
- Every system component MUST ship with: accessible name and keyboard behavior documented, all states (default, hover, focus, active, disabled, loading, error), responsive behavior, tests (unit plus automated accessibility scan), and a visual regression or story coverage.
- Prefer adopting a maintained headless or accessible component library (for example Radix UI, React Aria, Headless UI, Angular CDK and Angular Material, Vue's Reka UI, Svelte's Bits UI or Melt UI) for complex widgets (combobox, dialog, menu, date picker, tabs) over writing them. Evaluate: accessibility conformance and testing, keyboard and screen reader behavior, bundle size, maintenance activity, license, theming approach, SSR support, and upgrade history. Pin the version and wrap it in your own components so replacement is cheap.
- Do not fork a library silently. If you must patch, record why, upstream the fix where possible, and track the divergence.

### UX consistency

- Reuse established interaction patterns (navigation, confirmation of destructive actions, error placement, empty states, date and number formats). A new pattern needs a reason.
- Follow established UX principles: visibility of system status, match with the real world, user control and freedom, consistency, error prevention, recognition over recall, and minimalist design ([Nielsen's usability heuristics](https://www.nngroup.com/articles/ten-usability-heuristics/)). Confirm important design decisions with real users when the cost of being wrong is high.
- Keep copy consistent (verbs on buttons, capitalization, tone) and localizable: no concatenated sentences, no text baked into images, room for text expansion.

## Recommended practices

- Use a component workshop (Storybook or equivalent) as living documentation and a test surface for states and accessibility.
- Add visual regression tests for shared components and critical pages, reviewed by a human on change.
- Keep an inventory of component usage and dead components; delete unused ones.
- Measure bundle impact of a component before adding it to the shared layer.

## Implementation examples

Tokens in the Design Tokens Format Module (from [`examples/frontend-components`](../examples/frontend-components/README.md)). The palette holds values; each theme maps roles to the palette:

```json
{
  "palette": {
    "$type": "color",
    "blue-700": { "$value": { "colorSpace": "srgb", "components": [0.0431, 0.3098, 0.6196], "hex": "#0b4f9e" } },
    "white": { "$value": { "colorSpace": "srgb", "components": [1, 1, 1], "hex": "#ffffff" } }
  }
}
```

```json
{
  "color": {
    "$type": "color",
    "action": { "$value": "{palette.blue-700}" },
    "action-text": { "$value": "{palette.white}" }
  }
}
```

The build checks each declared pair, such as `{ "foreground": "action-text", "background": "action", "minimum": 4.5 }`, in every theme, and writes only role and scale custom properties into a `tokens` cascade layer. Components then use roles only:

```css
@layer components {
  .button--primary { color: var(--color-action-text); background: var(--color-action); }
  .dialog::backdrop { background: color-mix(in srgb, var(--color-scrim) 50%, transparent); }
}
```

Boundary rules in ESLint's flat config, tested with files that must fail:

```js
{
  files: ["src/ui/**/*.{ts,tsx}"],
  rules: { "no-restricted-imports": ["error", { patterns: [
    { group: ["**/features", "**/features/**"], message: "The design system must not depend on features." },
  ] }] },
},
{
  files: ["src/features/**/*.{ts,tsx}"],
  rules: { "no-restricted-imports": ["error", { patterns: [
    // "../projects/ProjectCard" reaches into another feature; "../projects" does not.
    { regex: "^\\.\\./(?!\\.\\.)[^/]+/.+", message: "Import another feature through its index." },
  ] }] },
},
```

A composable, accessible component API (React sketch; the same shape applies in other frameworks via slots):

```jsx
export function TextField({ label, hint, error, id, ...inputProps }) {
  const uid = useId(); const fieldId = id ?? uid;
  const describedBy = [hint && `${fieldId}-hint`, error && `${fieldId}-error`].filter(Boolean).join(" ") || undefined;
  return (
    <div>
      <label htmlFor={fieldId}>{label}</label>
      {hint && <p id={`${fieldId}-hint`}>{hint}</p>}
      {error && <p id={`${fieldId}-error`}><span className="visually-hidden">Error: </span>{error}</p>}
      <input id={fieldId} aria-invalid={error ? "true" : undefined} aria-describedby={describedBy} {...inputProps} />
    </div>
  );
}
```

## Evidence

[`examples/frontend-components`](../examples/frontend-components/README.md) has a small design system (tokens in the 2025.10 format, `Button`, `TextField`, `Tabs`, `Dialog`, `ExternalLink`) and two feature folders, with 64 test cases run in CI. On 2026-12-08:

- Every declared colour pair passed in the light, dark and high-contrast themes, and axe found no WCAG 2.2 A or AA violations in any theme, with the error field, another tab and the open dialog shown.
- ESLint refused a feature import from the design system, deep imports into another feature, and `dangerouslySetInnerHTML`.
- The native dialog moved focus in, made the page inert, closed on Escape, and returned focus to its opener; tabs followed the WAI-ARIA keyboard pattern; buttons kept a border and focus kept an outline in forced colours.
- Writing the tests found a CSS checker that missed one-line rules, a tab list that overflowed a 320 pixel screen, and a translucent backdrop colour with no contrast ratio. Each led to a rule above.
- Of 40 deliberate bugs, the first run caught 38. The survivors, controlled tabs that ignored their value and an older failing load that replaced a newer result, led to the controlled-mode and stale-load rules above.
- typescript-eslint 8.75.0 supports TypeScript below 6.1 only, so a project that lints with it cannot yet move to TypeScript 7.

The example has no component workshop, no pixel-comparison visual regression, no versioned package, and runs in Chromium only. The [frontend accessibility example](../examples/frontend-a11y/README.md) adds a React form tested by role and label.

## Anti-patterns

- Copy-pasted markup with local color values and one-off spacing.
- A single "God component" with dozens of props and mode flags.
- Components that fetch their own data and also render complex UI, impossible to test or reuse.
- A shared UI package that imports from feature code (circular, untestable).
- Building custom comboboxes, dialogs, or menus without the complete keyboard and ARIA behavior.
- A design system with no owner, no versioning, and no deprecation path.
- Dark mode implemented by inverting colors without checking contrast.

## Security considerations

Shared components are a high-leverage place for XSS defects: forbid raw HTML props, or require a sanitized type and a documented, reviewed escape hatch (`dangerouslySetInnerHTML`, `v-html`, `[innerHTML]`, `{@html}`). Review third-party UI libraries as dependencies (maintenance, supply chain, license). Link components that open new windows MUST set `rel="noopener"` where applicable and avoid unsafe URL schemes. See [frontend security](frontend-security.md).

## Performance considerations

Tree-shakeable imports, no whole-library imports, lazy loading for rarely used heavy components (editors, charts, maps), and avoiding runtime styling cost keep bundles small. Measure shared-layer additions. See [rendering and performance](rendering-and-performance.md).

## Testing requirements

- Unit test behavior through roles and labels (Testing Library or equivalent), not implementation details.
- Run an automated accessibility scan for each component state and a keyboard test for interactive components.
- Add visual regression for shared components; test theming and token contrast.
- Test boundary rules (import restrictions) in CI, and test the rules and style checkers themselves with inputs that must fail.
- Check generated token output is up to date and that every declared colour pair meets its minimum in every theme.

## AI agent instructions

Find and reuse existing components and tokens before writing new ones; do not introduce a new UI library or styling approach without a stated reason. Keep new components small, typed, and accessible with all states, and place them in the right layer. Do not use raw color or spacing values when tokens exist. Report any gap you worked around.

## Verification checklist

- [ ] Existing components and tokens reused; new shared components justified.
- [ ] Component API small and typed; native attributes forwarded; states covered.
- [ ] Dependency direction enforced (shared never imports features).
- [ ] Accessibility test and keyboard behavior verified for each interactive component.
- [ ] Theme and contrast checked for light, dark, and forced-colors where supported; every declared colour pair checked in every theme.
- [ ] Generated token CSS is current; component styles use tokens only.
- [ ] Bundle and dependency impact assessed.

## References

- [WAI-ARIA Authoring Practices Guide: Patterns](https://www.w3.org/WAI/ARIA/apg/patterns/), including [Tabs](https://www.w3.org/WAI/ARIA/apg/patterns/tabs/); checked 2026-12-08.
- [Design Tokens Format Module 2025.10](https://www.w3.org/community/reports/design-tokens/CG-FINAL-format-20251028/) and [Color Module 2025.10](https://www.w3.org/community/reports/design-tokens/CG-FINAL-color-20251028/), Design Tokens Community Group final reports; checked 2026-12-08.
- [MDN: The dialog element](https://developer.mozilla.org/docs/Web/HTML/Reference/Elements/dialog).
- [typescript-eslint: dependency versions](https://typescript-eslint.io/users/dependency-versions/); version 8.75.0 declares TypeScript `>=4.8.4 <6.1.0`.
- [MDN: CSS cascade layers](https://developer.mozilla.org/docs/Web/CSS/@layer) and [Using CSS custom properties](https://developer.mozilla.org/docs/Web/CSS/Using_CSS_custom_properties).
- [Nielsen Norman Group: 10 usability heuristics](https://www.nngroup.com/articles/ten-usability-heuristics/).
- [GOV.UK Design System](https://design-system.service.gov.uk/) and [Material Design](https://m3.material.io/) as examples of documented systems.
- Executable evidence: [frontend components example](../examples/frontend-components/README.md) and [frontend examples](../examples/frontend-a11y/README.md).

## Last reviewed

2026-12-08
