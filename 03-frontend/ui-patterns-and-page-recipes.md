---
id: frontend.ui-patterns-and-page-recipes
status: draft
owner: Frontend Standards Maintainer
last_reviewed: 2026-12-18
next_review: 2027-06-18
---
# UI patterns and page recipes

## Objective

Give teams a ready recipe for the parts of an interface that every product rebuilds: where icons and other visual assets come from, how to structure the application shell, sign-in and account pages, home pages, and search, and which proven pattern to use for dialogs, menus, notifications, tables, and similar components. The aim is that two teams building the same kind of page produce the same accessible, secure, and familiar result without re-deciding it.

## Scope

Covers sourcing and using icons, logos, illustrations, and fonts; page shell and navigation; sign-in, sign-up, and password recovery screens; home pages for public sites and signed-in applications; search boxes, suggestions, and results pages; and a catalog of common components with the pattern each one follows. It is a recipe page: the underlying rules live in [accessibility and semantic HTML](accessibility-and-semantic-html.md), [forms and UI states](forms-and-ui-states.md), [component architecture and design systems](component-architecture-and-design-systems.md), [frontend security](frontend-security.md), [rendering and performance](rendering-and-performance.md), and [authentication](../06-security/authentication.md), and this page links to them rather than restating them. Visual style (brand colors, type scale, spacing) belongs to each product's design system.

## Engineering principles

- **Familiar beats clever.** People already know how sign-in forms, search boxes, and menus behave on other sites (Jakob's law). Match those conventions unless research shows a better option for your users.
- **One source per asset type.** One icon set, one logo source, one font strategy per product, owned by the design system.
- **Use a published pattern.** Every interactive component follows a native element or a [WAI-ARIA Authoring Practices Guide (APG)](https://www.w3.org/WAI/ARIA/apg/patterns/) pattern; nothing is invented ad hoc.
- **The URL is part of the interface.** Pages, searches, filters, and tabs that people may share or bookmark have their own URL.
- **Security and privacy are part of the layout.** Sign-in, search, and third-party assets are attack surfaces; the recipe includes their controls.

## Requirements

### Icons

1. Use the design system's icon set if the product has one. Otherwise choose **one** maintained, permissively licensed open-source set and record the choice in an architecture decision record or the design system's documentation. Do not mix sets: stroke widths, corner radii, and metaphors clash.
2. Vetted general-purpose sets (check the license file of the version you install; licenses can change):

   | Set | License | Good fit |
   | --- | --- | --- |
   | [Lucide](https://lucide.dev) | ISC (with parts derived from Feather under MIT) | Default choice for product UI; large outline set with packages for React, Vue, Svelte, Angular, and plain SVG. |
   | [Heroicons](https://heroicons.com) | MIT | Small, polished outline and solid set; pairs naturally with Tailwind CSS. |
   | [Material Symbols](https://fonts.google.com/icons) | Apache 2.0 | Material Design products and Android parity; use the SVG downloads, not the icon font. |
   | [Phosphor](https://phosphoricons.com) | MIT | Needs several weights (thin to fill, duotone) from one family. |
   | [Tabler Icons](https://tabler.io/icons) | MIT | Very large outline set for dashboards and admin tools. |

3. Browse or compare sets with [Iconify](https://icon-sets.iconify.design), but install icons from the set's own package, or bundle them at build time; read the license of each set Iconify shows, because they differ.
4. **Brand and company logos** (sign-in providers, payment methods, social links) come from the owner's official brand or press kit and follow its usage guidelines. [Simple Icons](https://simpleicons.org) provides the SVG data under CC0, but the logos remain trademarks; using them does not grant permission to imply endorsement.
5. Deliver icons as inline SVG components or an SVG sprite imported per icon so unused icons are removed from the bundle. Do not use icon fonts for new work: they fail when fonts are blocked or overridden, can be read aloud as stray characters, and load the whole set.
6. Self-host icons, fonts, and illustrations. Do not load them at runtime from a third-party CDN: it widens the [Content Security Policy](frontend-security.md#content-security-policy), leaks visitor data to that host, and adds an availability dependency.
7. Make icons inherit color with `fill="currentColor"` or `stroke="currentColor"` and size them from design tokens (for example 16, 20, and 24 px). Directional icons (back, forward, next) are mirrored in right-to-left layouts; see [internationalization](internationalization-and-localization.md).
8. Decorative icons next to visible text get `aria-hidden="true"` and `focusable="false"`. An icon-only control MUST have an accessible name (`aria-label` or visually hidden text); add a visible tooltip on hover and focus where the meaning is not universal. Never convey status by an icon or color alone.
9. Interactive targets are at least 24 by 24 CSS pixels (WCAG 2.2 success criterion 2.5.8); aim for 44 by 44 on touch-first layouts. The icon can be smaller than its hit area.
10. Record each third-party asset set and its license in the project's third-party notices, as for any dependency.

### Illustrations, images, and fonts

- Use illustrations and photos the product owns or licenses, and record the license and source alongside the asset. Do not take images from search results or other sites.
- Serve images as described in [rendering and performance](rendering-and-performance.md): explicit `width` and `height`, responsive `srcset`, modern formats, and lazy loading below the fold. Give meaningful images a text alternative and decorative ones `alt=""`.
- Prefer the platform's system font stack for application UI. When the brand needs a web font, self-host an openly licensed font (for example from the files Google Fonts or Fontsource publish under the SIL Open Font License), subset it, preload only the primary weight, and use `font-display: swap`.

### Page shell and navigation

- Every page uses landmarks: a `header` with the product name or logo linking home, a `nav` with an accessible name for each navigation region, one `main`, and a `footer`. Add a "Skip to main content" link as the first focusable element.
- Every route sets a unique, descriptive `<title>` ("Invoices – Acme Billing") and has exactly one `h1`. On client-side route changes, update the title and move focus to the new `h1` or `main` ([accessibility](accessibility-and-semantic-html.md#keyboard-and-focus)).
- Navigation uses real links (`<a href>`), marks the current page with `aria-current="page"`, and keeps the same order on every page (WCAG 3.2.3). On narrow screens, collapse it behind a disclosure button with `aria-expanded`, not a hover menu.
- Use breadcrumbs for hierarchies deeper than two levels, following the [APG breadcrumb pattern](https://www.w3.org/WAI/ARIA/apg/patterns/breadcrumb/).
- Provide a custom 404 page that returns HTTP 404, keeps the shell, and offers search and a link home; see [SEO](seo-and-discoverability.md).

### Sign-in, sign-up, and recovery

The identity rules (OIDC with PKCE, password storage, MFA, sessions, enumeration) are in [authentication](../06-security/authentication.md). The screen recipe:

1. Use the identity provider's hosted or embeddable sign-in when the product has one. If you build the screen, use a real `<form method="post">` with visible labels and the rules in [forms and UI states](forms-and-ui-states.md).
2. Put the identifier and secret fields in this order with these attributes: `type="email"` (or `text`) with `autocomplete="username"`, then `type="password"` with `autocomplete="current-password"`. On sign-up and password change, use `autocomplete="new-password"`. These let password managers work; never block paste.
3. When the product supports passkeys, request them through form autofill (WebAuthn conditional mediation): add `webauthn` to the identifier's token (`autocomplete="username webauthn"`) and keep a password or other fallback for devices without a passkey.
4. Offer a "Show password" toggle as a `button type="button"` with `aria-pressed` that switches the field type, and leave the field's `name` and `autocomplete` unchanged.
5. Show one generic failure message ("Email or password is incorrect") without revealing whether the account exists, and keep the identifier filled in. Rate limiting and lockout responses also use non-revealing text.
6. Place "Forgot password?" next to the password field and "Create account" near the submit button. The recovery page sends the same response whether or not the address is registered.
7. Do not require a cognitive function test (remembering, transcribing, or solving a puzzle) to sign in unless an alternative or assistance is offered (WCAG 2.2 criterion 3.3.8). Allow password managers and copy-and-paste of one-time codes; mark the code field `autocomplete="one-time-code"` and `inputmode="numeric"`.
8. Social or enterprise sign-in buttons use the provider's official button assets and wording, and appear as equal-weight choices beside the primary form, not hidden behind it.
9. After sign-in, return the user to where they were only if the `returnTo` target is a validated same-origin path; otherwise go to the default home. See [redirects and navigation](frontend-security.md#redirects-and-navigation).
10. Sign-up asks only for what is needed to create the account; state password requirements before the user types, not only after a failure; and confirm the email with a link or code rather than a second "confirm email" field.
11. Sign-out is a `POST` (a button in a form) that ends the server session, not a plain link.
12. Keep third-party scripts (analytics, chat, tag managers) off sign-in, recovery, and payment pages.

### Home pages

The home page answers "where am I and what can I do here?" within the first screen.

- **Public or marketing home:** one `h1` stating what the product does and for whom, one primary call to action (with at most one secondary action), supporting evidence (features, social proof) below, and a footer with legal, contact, and accessibility statement links. The hero image is the likely Largest Contentful Paint element: give it dimensions, `fetchpriority="high"`, and no lazy loading. Avoid auto-rotating carousels; if one is unavoidable it needs pause controls (WCAG 2.2.2).
- **Signed-in application home:** lead with the user's next actions and recent items (resume where they left off), then summaries. Every widget has its own loading, empty, and error state, and one failing widget does not blank the page ([UI states](forms-and-ui-states.md#ui-states-for-data-driven-views)). A first-run empty state explains what to do first.
- The product logo in the header links to the home page; the home page itself shows the logo without linking to itself, or marks it with `aria-current="page"`.

### Search

1. Wrap the search form in the `<search>` element (supported in current major browsers). If your support matrix includes browsers without it, use `<form role="search">` instead; do not use both, which creates nested landmarks. Use `<input type="search" name="q">` with a label; a visually hidden label is acceptable when a visible magnifier button names the action ("Search").
2. Submit with `method="get"` so results have a shareable, bookmarkable URL (`/search?q=term`), and the form works without JavaScript. Reflect filters, sort, and page in the URL; validate and normalize them on read ([state management](state-management-and-data-fetching.md)).
3. Place global search in the header, in the same position on every page. A keyboard shortcut (commonly `/`) is optional; it MUST NOT fire while focus is in a text field, and it must be disclosed and possible to turn off or remap if it is a single character (WCAG 2.1.4).
4. Live suggestions or search-as-you-type follow the full [APG combobox pattern](https://www.w3.org/WAI/ARIA/apg/patterns/combobox/) (or use a design-system combobox that does). Debounce input by about 200 to 300 ms, cancel stale requests with `AbortController`, and ignore responses that arrive out of order.
5. Announce the result count after each search in a `role="status"` region ("24 results for 'invoice'"). Keep the query in the box and in the page title ("Search: invoice – Acme").
6. The no-results state explains that nothing matched, repeats the query, suggests corrections or broader terms, and offers to clear filters. Distinguish it from a failed search.
7. Highlight matched terms with escaped text and a `<mark>` element built by the framework, never by inserting the query into HTML.
8. Paginate or load more with real links or a "Load more" button that keeps focus in place and announces the new count. Avoid infinite scroll when the page has a footer people need or when results must be shareable.

### Common component patterns

Use the native element or APG pattern listed. Prefer the design system's or a maintained accessible library's implementation (see [component architecture](component-architecture-and-design-systems.md#design-system-governance)) over building one.

| Component | Use | Key behavior |
| --- | --- | --- |
| Modal dialog | `<dialog>` with `showModal()` | Focus moves in, page is inert, Escape closes, focus returns to the opener. Use for short, blocking tasks only. |
| Confirmation of destructive action | Dialog naming the object and consequence | Buttons say the action ("Delete project"), not "OK". Offer undo instead of confirmation when the action is reversible. |
| Disclosure, accordion, FAQ | `<details>`/`<summary>` or [APG accordion](https://www.w3.org/WAI/ARIA/apg/patterns/accordion/) | Content stays findable with in-page search when collapsed where the platform supports it. |
| Dropdown menu of actions | [APG menu button](https://www.w3.org/WAI/ARIA/apg/patterns/menu-button/) | Arrow keys move, Escape closes and returns focus. Use plain links in a list for site navigation, not `role="menu"`. |
| Choosing a value | `select`, radios, or [APG combobox](https://www.w3.org/WAI/ARIA/apg/patterns/combobox/) | See [forms](forms-and-ui-states.md#form-structure). |
| Tabs | [APG tabs](https://www.w3.org/WAI/ARIA/apg/patterns/tabs/) | Arrow keys between tabs; reflect the selected tab in the URL when it is shareable. |
| Tooltip | [APG tooltip](https://www.w3.org/WAI/ARIA/apg/patterns/tooltip/) | Appears on hover and focus, dismissible with Escape, never the only place essential information lives (WCAG 1.4.13). |
| Toast or notification | `role="status"` live region (or `role="alert"` for urgent errors) | Persist until dismissed when it contains an action or error; do not auto-dismiss important messages; never steal focus. |
| Data table | `<table>` with `caption` and `th scope` | Sortable headers are buttons with `aria-sort`; filters and sort in the URL; responsive tables scroll inside a labeled region. |
| Pagination | `nav` with `aria-label="Pagination"` and links | Current page marked with `aria-current="page"`; previous and next have text names. |
| Cards linking elsewhere | One link per card on the heading, expanded with CSS | Avoid wrapping the whole card in `<a>` when it contains other controls. |
| Carousel | [APG carousel](https://www.w3.org/WAI/ARIA/apg/patterns/carousel/) | No auto-rotation, or a visible pause control. |
| Theme switcher (light, dark, system) | Radio group or menu button | Default to `prefers-color-scheme`, store the choice, and avoid a flash of the wrong theme by applying it before first paint. |
| Cookie or consent banner | Non-modal region | Equal-weight accept and reject choices; no tracking before consent where law requires it; see [privacy](../06-security/privacy-and-personal-data.md). |

## Recommended practices

- Keep a small "page recipes" area in the design system's documentation with live, copyable examples of the sign-in page, search page, app home, and empty states, so product teams start from them.
- Use [GOV.UK Design System](https://design-system.service.gov.uk) and the [U.S. Web Design System](https://designsystem.digital.gov) patterns as research-backed references for page flows (sign-in, question pages, check answers) when your design system has no equivalent.
- Prefer a command palette (`Ctrl`/`Cmd` + `K`) only for applications with many actions, and keep the same actions reachable from visible navigation.
- Show an avatar or initials with the account name in a menu button for account actions (profile, settings, sign out) at the end of the header.
- Measure search: log anonymized zero-result queries and use them to improve synonyms and content.

## Implementation examples

Icon-only button and decorative icon (Lucide in React; the same attributes apply to any set):

```tsx
import { Trash2, Download } from "lucide-react";

<button type="button" aria-label="Delete invoice INV-1042" onClick={onDelete}>
  <Trash2 aria-hidden="true" focusable="false" size={20} />
</button>

<a href="/reports/2026-11.csv" download>
  <Download aria-hidden="true" focusable="false" size={16} /> Download report
</a>
```

Sign-in form with password manager and passkey autofill support:

```html
<main id="main">
  <h1>Sign in to Acme</h1>
  <form method="post" action="/session">
    <input type="hidden" name="csrf_token" value="…">
    <label for="username">Email address</label>
    <input id="username" name="username" type="email" autocomplete="username webauthn" required>

    <label for="password">Password</label>
    <input id="password" name="password" type="password" autocomplete="current-password" required>
    <button type="button" aria-pressed="false" aria-controls="password">Show password</button>
    <a href="/account/recover">Forgot password?</a>

    <button type="submit">Sign in</button>
    <p id="form-status" role="status"></p>
  </form>
  <p>New to Acme? <a href="/signup">Create an account</a></p>
</main>
```

Global search that works without JavaScript:

```html
<search>
  <form method="get" action="/search">
    <label for="site-search" class="visually-hidden">Search Acme</label>
    <input id="site-search" name="q" type="search" maxlength="200" autocomplete="off">
    <button type="submit">
      <svg aria-hidden="true" focusable="false" width="20" height="20"><use href="/icons.svg#search"></use></svg>
      <span class="visually-hidden">Search</span>
    </button>
  </form>
</search>
<p role="status" id="result-count">24 results for “invoice”</p>
```

Search-as-you-type that discards stale responses:

```ts
let controller: AbortController | undefined;
let timer: number | undefined;

input.addEventListener("input", () => {
  window.clearTimeout(timer);
  timer = window.setTimeout(async () => {
    controller?.abort();                       // cancel the previous request
    controller = new AbortController();
    const q = input.value.trim();
    if (q.length < 2) return renderSuggestions([]);
    try {
      const res = await fetch(`/api/suggest?q=${encodeURIComponent(q)}`, { signal: controller.signal });
      if (!res.ok) throw new Error(String(res.status));
      renderSuggestions(await res.json());     // render with textContent, never innerHTML
    } catch (error) {
      if ((error as Error).name !== "AbortError") renderSuggestionError();
    }
  }, 250);
});
```

## Anti-patterns

- Mixing two or three icon sets; using an icon font; hotlinking icons, fonts, or images from a third-party CDN.
- Icon-only buttons without an accessible name; a hamburger menu on wide screens with plenty of room; navigation that only opens on hover.
- Copying a competitor's logo or a brand's logo from an image search instead of its official press kit.
- Sign-in forms that block paste, split the password into boxes, use `autocomplete="off"`, or reveal "No account with that email".
- CAPTCHA puzzles as the only way to sign in; sign-out implemented as a `GET` link.
- An unvalidated `?next=` redirect after sign-in.
- Search that only works with JavaScript, has no label, puts the query into the page as HTML, or shows a blank area when nothing matches.
- Toasts that disappear in three seconds while carrying an error or an undo action; modal dialogs for non-blocking information.
- Auto-rotating hero carousels; home pages with several competing primary buttons.

## Security considerations

Sign-in and recovery screens must not reveal account existence, must post over HTTPS with CSRF protection for cookie sessions, and must exclude third-party scripts. Validate post-login redirect targets. Search queries are untrusted input: limit length on client and server, encode them wherever they are shown (results heading, title, highlighted snippets), rate-limit suggestion endpoints, and do not put personal data or tokens in query strings that end up in logs or analytics. Self-hosting icons and fonts keeps the [Content Security Policy](frontend-security.md#content-security-policy) narrow. SVGs from untrusted sources can contain script; only ship SVGs from the vetted set or after sanitizing. See [frontend security](frontend-security.md) and [authentication](../06-security/authentication.md).

## Performance considerations

Import icons individually so the bundle contains only those used; an SVG sprite is cacheable across pages. Subset and self-host fonts and preload only the primary one. On the home page, prioritize the Largest Contentful Paint image and defer below-the-fold widgets. Debounce search input, cancel stale requests, and cache recent suggestion results briefly. Keep the sign-in page small and free of non-essential scripts so it loads fast on slow connections. Budgets and measurement are in [rendering and performance](rendering-and-performance.md).

## Testing requirements

- Run an automated accessibility scan on the sign-in page, home page, search results (with results, no results, and error), and each component state.
- Test by keyboard: skip link, navigation, menu button, dialog focus trap and return, tabs, combobox suggestions, and the search shortcut not firing inside text fields.
- Test the sign-in flow with a password manager and with paste, the generic error message for unknown and wrong-password cases, rejection of an off-site `returnTo`, and that sign-out ends the server session.
- Test search without JavaScript, with a query containing HTML and quotes (rendered as text), with slow and out-of-order responses, and that the URL restores the same results.
- Check icon-only controls have names and that layouts work at 320 px and in right-to-left if supported. Locate elements in end-to-end tests by role and name ([end-to-end testing](../10-testing-and-quality/end-to-end-and-ui-testing.md)).

## AI agent instructions

Before building a page, look for the project's design system, icon set, and existing sign-in, search, and home components, and reuse them. If no icon set exists, propose one from the vetted table and say which; do not add a second set. Import icons individually and self-host assets. Build sign-in and search with native forms and the attributes in this recipe, and component interactions from the listed native element or APG pattern. Never invent brand logos or fetch them from arbitrary sites. Report which states and keyboard paths you checked and which you could not run.

## Verification checklist

- [ ] One icon set, recorded with its license; icons imported per icon and self-hosted; no icon fonts.
- [ ] Decorative icons hidden from assistive technology; every icon-only control has an accessible name and a target of at least 24 by 24 px.
- [ ] Brand logos come from official sources and follow their guidelines.
- [ ] Landmarks, skip link, unique titles, one `h1`, `aria-current` on the active navigation item.
- [ ] Sign-in uses correct `autocomplete` tokens, allows paste and password managers, shows a generic error, validates `returnTo`, and signs out with `POST`.
- [ ] Home page has one clear primary action, an optimized LCP element, and resilient widgets with empty and error states.
- [ ] Search uses `<search>`, a labeled `type="search"` input, a GET URL, announced result counts, and a helpful no-results state.
- [ ] Every interactive component follows a native element or the listed APG pattern; toasts with errors or actions persist.

## References

- [W3C WAI-ARIA Authoring Practices Guide: Patterns](https://www.w3.org/WAI/ARIA/apg/patterns/); checked 2026-12-18.
- [WCAG 2.2](https://www.w3.org/TR/WCAG22/) success criteria [2.5.8 Target Size (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html), [3.3.8 Accessible Authentication (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum.html), [2.1.4 Character Key Shortcuts](https://www.w3.org/WAI/WCAG22/Understanding/character-key-shortcuts.html), [1.4.13 Content on Hover or Focus](https://www.w3.org/WAI/WCAG22/Understanding/content-on-hover-or-focus.html), [2.2.2 Pause, Stop, Hide](https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html), and [3.2.3 Consistent Navigation](https://www.w3.org/WAI/WCAG22/Understanding/consistent-navigation.html).
- [MDN: The search element](https://developer.mozilla.org/docs/Web/HTML/Reference/Elements/search) and [HTML autocomplete attribute](https://developer.mozilla.org/docs/Web/HTML/Attributes/autocomplete); checked 2026-12-18.
- [web.dev: Sign in with a passkey through form autofill](https://web.dev/articles/passkey-form-autofill) and [Sign-in form best practices](https://web.dev/articles/sign-in-form-best-practices); checked 2026-12-18.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html).
- Icon set licenses: [Lucide license](https://lucide.dev/license), [Heroicons](https://github.com/tailwindlabs/heroicons), [Material Symbols](https://github.com/google/material-design-icons), [Phosphor](https://github.com/phosphor-icons/core), [Tabler Icons](https://github.com/tabler/tabler-icons), [Simple Icons](https://github.com/simple-icons/simple-icons); checked 2026-12-18. Re-check before upgrading a major version.
- [GOV.UK Design System](https://design-system.service.gov.uk) and [U.S. Web Design System](https://designsystem.digital.gov) for research-backed page patterns.

## Last reviewed

2026-12-18
