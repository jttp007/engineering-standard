---
id: frontend.accessibility-and-semantic-html
status: draft
owner: Frontend Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Accessibility and semantic HTML

## Objective

Make every interface perceivable, operable, understandable, and robust for people using keyboards, screen readers, magnification, voice control, and other assistive technology, and for everyone in difficult conditions.

## Scope

Covers semantic HTML, keyboard and focus, names and ARIA, color and contrast, motion, and accessibility testing. Form-specific behavior is in [forms and UI states](forms-and-ui-states.md). This page does not give legal advice; accessibility law and contracts vary by jurisdiction and customer.

## Engineering principles

- **Semantics first.** The right element gives name, role, state, keyboard behavior, and focus for free. ARIA repairs gaps; it does not replace native elements.
- **Accessible by construction, verified by test.** Put the rules in components and the design system, then check with automation and by hand.
- **Automation finds a subset of problems.** Passing an automated scan is a floor, not a conformance claim.

## Requirements

### Target

- Target **WCAG 2.2 Level AA** (a W3C Recommendation since 12 December 2024) unless a stricter requirement applies. WCAG 2.2 added nine success criteria (including 2.4.11 Focus Not Obscured, 2.5.7 Dragging Movements, 2.5.8 Target Size Minimum, 3.2.6 Consistent Help, 3.3.7 Redundant Entry, and 3.3.8 Accessible Authentication) and removed 4.1.1 Parsing. Level AA includes 2.4.11, 2.5.7, 2.5.8, 3.2.6, 3.3.7, and 3.3.8.
- Record any known gap with its user impact, owner, and fix date; do not hide it.

### Semantic structure

- Set `lang` on `<html>`, a unique descriptive `<title>` per page and per route change, and a viewport meta tag that does not disable zoom.
- Use landmarks (`header`, `nav`, `main`, `footer`; label a landmark when there is more than one of a kind), one `h1` per page, and headings in logical order that describe content, not size.
- Use lists for lists, `table` with `th scope`, `caption` for data tables, `button` for actions, and `a href` for navigation. Never use a `div` or `span` with a click handler as a button or link.
- Provide a "skip to main content" link as the first focusable element.
- Use native elements for disclosures (`details`), dialogs (`dialog` with `showModal()`), and selection (`select`, `input type=radio|checkbox`) before building custom ones.

### Keyboard and focus

- Everything operable by mouse or touch MUST be operable by keyboard, in an order that matches the visual and logical order, without traps (2.1.1, 2.1.2, 2.4.3).
- Focus MUST be visible (2.4.7) and not hidden behind sticky headers or banners (2.4.11). Use `:focus-visible` with an outline of at least 2 px and sufficient contrast; never `outline: none` without a replacement.
- Manage focus on dynamic changes: after in-page navigation or route change move focus to the new page heading or `main`; when opening a modal move focus inside and return it to the trigger on close; when an error summary appears move focus to it; when content is removed, move focus to a logical neighbor, not to `body`.
- Avoid positive `tabindex`. Use `tabindex="-1"` only for programmatic focus targets (headings, error summaries, `main`).
- Provide a non-dragging alternative for drag interactions (2.5.7). Pointer targets are at least 24 by 24 CSS pixels, or have equivalent spacing (2.5.8); aim for 44 by 44 on touch.

### Names, roles, states, and ARIA

- Every control has an accessible name from a visible `label`, content, or `aria-label` as a last resort. The visible label text MUST be contained in the accessible name (2.5.3 Label in Name). A placeholder is not a label.
- Use ARIA only when no native element fits. Follow the [ARIA Authoring Practices Guide](https://www.w3.org/WAI/ARIA/apg/) pattern completely (keyboard behavior, focus, states) or do not use the role. Incorrect ARIA is worse than none.
- Keep state attributes in sync with reality (`aria-expanded`, `aria-current`, `aria-invalid`, `aria-busy`, `aria-selected`).
- Announce dynamic updates that the user did not trigger by moving focus: use a polite live region (`role="status"`) for non-urgent status and `role="alert"` for errors that need immediate attention (4.1.3). Render the live region container before its content changes.
- Give images a text alternative that conveys purpose; use `alt=""` for decorative images. Give icon-only buttons a name. Provide captions and transcripts for media.

### Color, contrast, and motion

- Text contrast at least 4.5:1 (3:1 for large text), and 3:1 for UI component boundaries, focus indicators, and meaningful graphics (1.4.3, 1.4.11). Do not rely on color alone to convey meaning (1.4.1).
- Support 200% text resize and 400% zoom (320 CSS px wide) without loss of content or two-dimensional scrolling (1.4.4, 1.4.10), and user text-spacing overrides (1.4.12). See [responsive design](responsive-design-and-browser-compatibility.md).
- Respect `prefers-reduced-motion` and avoid flashing content (more than three flashes per second). Provide pause, stop, or hide for moving content longer than five seconds (2.2.2).
- Do not set time limits without warning and an extension option (2.2.1), and do not require re-entering information already provided in the same flow (3.3.7).
- Accessible authentication: do not require a cognitive function test (remembering or transcribing a code, solving a puzzle) without an alternative; allow password managers and paste (3.3.8).

## Recommended practices

- Build accessibility acceptance criteria into each ticket ("operable by keyboard; error announced; tested at 320 px").
- Test with at least one screen reader on each major platform your users use (for example NVDA with Firefox or Chrome on Windows, VoiceOver with Safari on macOS and iOS, TalkBack on Android), and with browser zoom and forced-colors mode.
- Enforce accessibility lint rules in CI (for example `eslint-plugin-jsx-a11y`, Angular template accessibility rules, `eslint-plugin-vuejs-accessibility`, Svelte's built-in a11y warnings) and run axe on key pages and component states.
- Include people with disabilities in usability research where possible.

## Implementation examples

Skip link, landmark, and native button (from the [examples app](../examples/frontend-a11y/README.md)):

```html
<a class="skip-link" href="#main">Skip to main content</a>
<header>…<nav aria-label="Primary">…</nav></header>
<main id="main" tabindex="-1">
  <h1>Create your account</h1>
  …
  <button type="submit">Create account</button>
</main>
```

Focus indicator and minimum target (CSS), verified in a browser test that tabs through every control:

```css
:focus-visible { outline: 3px solid #1a1a1a; outline-offset: 2px; }
button, input, a { min-height: 1.5rem; }   /* at least 24 CSS px */
@media (prefers-reduced-motion: reduce) { * { transition: none !important; animation: none !important; } }
```

An automated check in Playwright (the same scan runs on every state of the example):

```js
import AxeBuilder from "@axe-core/playwright";
const { violations } = await new AxeBuilder({ page })
  .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
expect(violations).toEqual([]);
```

## Anti-patterns

- `div`/`span` buttons and links; click handlers on non-interactive elements.
- Placeholder as the only label; icon-only controls without names.
- `outline: none` with no replacement; focus order that differs from reading order; modals that do not trap or restore focus.
- `role="button"` on an `a` without keyboard handling; ARIA that contradicts native semantics (`<button role="link">`).
- Color-only error indication; low-contrast gray text and borders.
- Auto-playing carousels or animations without controls.
- Claiming "WCAG compliant" from an automated score.

## Security considerations

Accessible does not mean unsafe: do not expose sensitive data in live regions or off-screen text for all users. Do not disable paste on password fields (it blocks password managers and conflicts with 3.3.8). Hidden or off-screen text must follow the same output-encoding rules as visible text.

## Performance considerations

Native elements are lighter than custom widgets. Avoid large live-region updates and excessive DOM depth; they slow assistive technology. Reduce motion by default on low-power preferences.

## Testing requirements

- CI: axe (or equivalent) scan of key pages and of each component state (default, focus, error, loading, empty, open/closed). Treat violations as failures.
- Manual per feature: keyboard-only pass, zoom to 400%, 320 px width, screen reader pass for new patterns, forced-colors and reduced-motion check.
- Record what automation cannot find. The examples suite shows axe accepting a placeholder-only input and an unreachable `div` button; those need human review.

## AI agent instructions

Use native elements and the project's design-system components. Give every control a visible label and accessible name. Do not remove focus outlines. When adding a dynamic update or dialog, state how focus moves and what is announced. Run the automated scan and then describe the keyboard behavior you verified; if you could not run a browser, say that the keyboard behavior is unverified.

## Verification checklist

- [ ] Landmarks, one `h1`, ordered headings, page title, and `lang` are correct.
- [ ] Every control is operable by keyboard with visible focus, no trap, and a sensible order.
- [ ] Names, roles, and states are correct; ARIA follows a published pattern.
- [ ] Contrast, zoom to 400%, 320 px reflow, and text spacing pass.
- [ ] Dynamic changes move focus or announce through a live region.
- [ ] Automated scan clean; manual keyboard and screen reader checks recorded.

## References

- [WCAG 2.2](https://www.w3.org/TR/WCAG22/), W3C Recommendation, 12 December 2024; and [What's new in WCAG 2.2](https://www.w3.org/WAI/standards-guidelines/wcag/new-in-22/); checked 2026-12-07.
- [ARIA Authoring Practices Guide](https://www.w3.org/WAI/ARIA/apg/) and [Using ARIA](https://www.w3.org/TR/using-aria/); checked 2026-12-07.
- [axe-core rules](https://dequeuniversity.com/rules/axe/) and [@axe-core/playwright](https://www.npmjs.com/package/@axe-core/playwright).
- [MDN: HTML dialog element](https://developer.mozilla.org/docs/Web/HTML/Element/dialog) and [`:focus-visible`](https://developer.mozilla.org/docs/Web/CSS/:focus-visible).
- Executable evidence: [frontend examples](../examples/frontend-a11y/README.md).

## Last reviewed

2026-12-07
