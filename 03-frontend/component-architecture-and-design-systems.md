---
id: frontend.component-architecture-and-design-systems
status: draft
owner: Frontend Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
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
- Make components controlled or uncontrolled deliberately and document which; support both for form controls where practical.
- Keep side effects out of render. Clean up subscriptions, timers, and listeners. Avoid hidden global state.
- Co-locate a component's styles, tests, and stories. Avoid deep cross-imports between feature folders; expose each feature through one public entry point.

### Folder and dependency structure

- Organize by feature or domain first, then by technical type inside it (`features/billing/…`); keep a small shared layer (`ui/`, `lib/`) with no dependency on features. Dependencies point inward: features may use shared UI; shared UI MUST NOT import features.
- Enforce boundaries with lint rules or dependency checks in CI (for example import restrictions), not just convention.
- Keep one source for icons, fonts, and images; avoid per-feature copies.

### Design tokens and styling

- Define design tokens for color, typography, spacing, radius, elevation, motion, and breakpoints as the single source of truth (CSS custom properties, or a token pipeline that outputs them). Components reference tokens, never raw values.
- Name tokens by role (`--color-text-muted`, `--space-4`), not appearance (`--gray-600`) at the component layer. Provide light, dark, and high-contrast variants through tokens, and verify contrast for every pairing in every theme.
- Choose one styling approach per application (CSS Modules, utility classes such as Tailwind, CSS-in-JS with zero-runtime extraction, or framework-scoped styles) and apply it consistently. Avoid runtime CSS-in-JS in performance-sensitive paths; it adds JavaScript cost on the main thread.
- Use the cascade deliberately: low specificity, no `!important` except for utilities, no styling by DOM depth. Use cascade layers (`@layer`) to control order between reset, tokens, components, and overrides.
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

Token layer and a component that uses only tokens (CSS):

```css
@layer reset, tokens, components;
@layer tokens {
  :root {
    --color-text: #1b1b1b;
    --color-action: #0b4f9e;
    --color-action-text: #fff;
    --space-2: 0.5rem;
    --space-3: 0.75rem;
    --radius-1: 4px;
  }
  @media (prefers-color-scheme: dark) { :root { --color-text: #f2f2f2; --color-action: #8ab4f8; --color-action-text: #0b1b33; } }
}
@layer components {
  .button { padding: var(--space-3) var(--space-3); color: var(--color-action-text); background: var(--color-action); border-radius: var(--radius-1); }
}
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

The [examples](../examples/frontend-a11y/README.md) include a React form tested by role and label with an automated scan, and the stylesheet uses role-named custom properties whose contrast is verified by the browser scan.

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
- Test boundary rules (import restrictions) in CI.

## AI agent instructions

Find and reuse existing components and tokens before writing new ones; do not introduce a new UI library or styling approach without a stated reason. Keep new components small, typed, and accessible with all states, and place them in the right layer. Do not use raw color or spacing values when tokens exist. Report any gap you worked around.

## Verification checklist

- [ ] Existing components and tokens reused; new shared components justified.
- [ ] Component API small and typed; native attributes forwarded; states covered.
- [ ] Dependency direction enforced (shared never imports features).
- [ ] Accessibility test and keyboard behavior verified for each interactive component.
- [ ] Theme and contrast checked for light, dark, and forced-colors where supported.
- [ ] Bundle and dependency impact assessed.

## References

- [WAI-ARIA Authoring Practices Guide: Patterns](https://www.w3.org/WAI/ARIA/apg/patterns/); checked 2026-12-07.
- [Design Tokens Community Group format](https://www.designtokens.org/) (specification in progress).
- [MDN: CSS cascade layers](https://developer.mozilla.org/docs/Web/CSS/@layer) and [Using CSS custom properties](https://developer.mozilla.org/docs/Web/CSS/Using_CSS_custom_properties).
- [Nielsen Norman Group: 10 usability heuristics](https://www.nngroup.com/articles/ten-usability-heuristics/).
- [GOV.UK Design System](https://design-system.service.gov.uk/) and [Material Design](https://m3.material.io/) as examples of documented systems.
- Executable evidence: [frontend examples](../examples/frontend-a11y/README.md).

## Last reviewed

2026-12-07
