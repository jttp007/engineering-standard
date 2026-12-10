---
id: technology.frontend.react
status: draft
owner: Frontend Standards Maintainer
last_reviewed: 2026-12-08
next_review: 2027-06-08
---
# React

## Version context

- On 2026-12-08 the latest stable `react` and `react-dom` is **19.3.1** (npm `latest`, published 2026-10-14). It shipped the same day as React's fixes for two Server Components advisories (a denial of service through Server Functions, and remote code execution involving typed arrays), which were also released as patch versions of 19.0, 19.1 and 19.2 alongside the [Next.js security release](https://nextjs.org/blog/nextjs-security-update-october-14-2026) that depends on them. If you render on the server, treat the `react-server-dom-*` packages and your framework's copy of React as security-relevant.
- React 19 added Actions, `useActionState`, `useOptimistic`, `use`, `ref` as a prop, and document metadata support; check the official upgrade guide before moving from 18.
- React is a UI library, not a framework. Routing, data loading, and server rendering come from a framework (Next.js, React Router, TanStack Start, Expo for native; native apps follow the [React Native guide](../mobile/react-native.md)) or from your own setup; for a client-only single-page app, use [Vite](vite.md) as the build tool. Choose one and record it in an ADR.
- Pin `react`, `react-dom`, the renderer, the build tool, and test libraries together with exact versions and a lockfile. Frameworks constrain the React version; follow their compatibility notes.
- The examples referenced on this page were run with React 19.3.1, Vitest 5.1.2, jsdom 31.0.1, and Testing Library React 16.3.3: a client-side form with an `onSubmit` handler in the [frontend examples](../../examples/frontend-a11y/README.md), and forms built on `useActionState` and Server Functions in the [Next.js example](../../examples/nextjs/README.md).

## Recommended architecture

- Use function components and hooks only. Do not write new class components.
- Organize by feature (`features/billing/`), with shared primitives in a design-system package (see [component architecture](../../03-frontend/component-architecture-and-design-systems.md)). Features import from the design system, never the reverse.
- Keep components small and single-purpose; separate data loading, state, and presentation so presentation components can be tested with props alone.
- Follow the state placement rules in [state management](../../03-frontend/state-management-and-data-fetching.md): local state first, URL for shareable state, a server-state cache for remote data, a global store only when justified.
- Wrap route-level and widget-level subtrees in error boundaries and use `Suspense` for loading states so every data view has loading, empty, error, and success states.
- Enable `StrictMode` in development and keep it on; fix the double-invocation problems it reveals.

## Project structure

```text
src/
  app/            routing, providers, error boundaries
  features/<name>/ components, hooks, api, tests
  components/     design-system primitives
  lib/            framework-free utilities (validation, redirect, formatting)
```

## Coding conventions

- Follow the Rules of Hooks; enforce with `eslint-plugin-react-hooks`, including the exhaustive-deps rule, and treat warnings as errors in CI.
- Derive values during render instead of copying props into state. Use `key` to reset state; use stable, unique keys (never array index for reorderable lists).
- Do not use effects to synchronize state that can be computed, to respond to events, or to fetch data when a framework loader or cache exists. Effects are for synchronizing with external systems, and they need cleanup.
- Use `useId` for label and `aria-describedby` relationships so server and client IDs match.
- Pass handlers and values in straightforward form; add `memo`, `useMemo`, or `useCallback` only after profiling (or follow the React Compiler if your toolchain adopts it, and do not mix manual and compiler memoization without understanding).
- Use labels, error summaries, and `aria-invalid` as in [forms and UI states](../../03-frontend/forms-and-ui-states.md); the example `SignupForm.jsx` shows the pattern with controlled inputs, including moving focus to the error summary.
- With form actions (`<form action={fn}>` and `useActionState`), React resets uncontrolled fields after the action finishes. Return the submitted values in the action's state and use them as `defaultValue`, so a failed submission keeps what the user typed; use the hook's pending flag to disable the submit button. The Next.js example's `ProjectForm.tsx` does both and its tests check them.
- Make components that call an action take it as a prop, so tests can pass a fake.

## Dependency management

- Commit the lockfile; install with `npm ci`; pin exact versions for the React family and build tooling.
- Prefer platform features and a small set of maintained libraries (router, data cache, form helper, test tools). Check each dependency's maintenance, size, and React 19 compatibility.
- Keep `react` and `react-dom` on identical versions; use overrides only with a recorded reason.

## Security requirements

- JSX escapes text and attribute values. Treat `dangerouslySetInnerHTML` as a reviewed boundary: sanitize with DOMPurify and an allow-list at the point of use, and add a test.
- Validate any URL placed in `href`, `src`, or `action` (reject `javascript:` and untrusted schemes); validate redirects as in [frontend security](../../03-frontend/frontend-security.md).
- Do not put secrets in client code or in `VITE_`/`PUBLIC_`-prefixed variables. Do not store tokens in web storage.
- With server rendering or Server Components, do not pass whole records or secrets to client components; serialize only what the client needs. Treat Server Functions (`"use server"`) as public endpoints: authenticate, authorize, validate, and rate-limit each one, and keep React and the framework patched, since server-side React features have had security advisories (most recently in October 2026). The [Next.js guide](nextjs.md) shows these checks tested.
- Enforce a CSP without `'unsafe-inline'` for scripts.

## Testing strategy

- Test behavior through the accessibility tree with Testing Library: `getByRole`, labels, and user-event (typing, keyboard). Avoid testing implementation details.
- Run `jest-axe` or `axe-core` in component tests as a smoke check, and Playwright with `@axe-core/playwright` in real browsers for contrast, focus, and layout (jsdom cannot compute these).
- Cover loading, empty, error, success, double submission, and out-of-order responses with a mocked network boundary.
- The frontend example runs 4 React tests (Vitest, jsdom, Testing Library, axe) covering the error summary, focus move, pending state blocking double submit, and failure status. The Next.js example adds 7 for two `useActionState` forms with fake actions: the form data sent, the summary's focus and links to `useId` field IDs, accessible descriptions, kept values, the singular and plural headings, the status message, a disabled button while the action is pending, and axe. A deliberately removed `disabled={pending}`, focus call, `aria-describedby`, kept value, or summary link was each caught.

## Performance considerations

- Profile with React DevTools Profiler before memoizing; fix the cause (state too high, unstable props, large lists) first.
- Split routes with `lazy` and `Suspense`; virtualize long lists; avoid creating heavy objects in render.
- Use transitions (`useTransition`, `useDeferredValue`) to keep input responsive during expensive updates; keep INP under 200 ms (see [rendering and performance](../../03-frontend/rendering-and-performance.md)).
- Avoid layout shift by reserving space for async content.

## Deployment standards

- Build with the framework, or with [Vite](vite.md) for single-page apps (`@vitejs/plugin-react` 6.3.1 requires Vite 8), in production mode; serve fingerprinted assets with immutable caching and HTML with revalidation.
- Set CSP and security headers at the server or CDN; upload source maps to the error tracker rather than serving them publicly unless intended.
- Gate deploys on type checks, lint (including hooks and accessibility rules such as `eslint-plugin-jsx-a11y`), unit and end-to-end tests, bundle budgets, and dependency audit.
- Support rollback by keeping previous immutable builds available.

## Common anti-patterns

- Copying props to state, then syncing with effects.
- `useEffect` for data fetching without cancellation or caching, causing races and duplicate requests.
- Index keys on reorderable lists; unstable keys that remount components.
- A giant context holding frequently changing values that re-render the whole tree.
- Clickable `div`s instead of `button` or `a`; missing labels.
- Memoization everywhere without measurement; `any` types hiding prop contracts.
- `dangerouslySetInnerHTML` with unsanitized data; suppressing hydration warnings.

## Production readiness checklist

- [ ] React and renderer pinned together; lockfile committed; upgrade notes reviewed.
- [ ] Hooks and accessibility lint rules enforced at error level in CI.
- [ ] Every data view has loading, empty, error, and success states with tests.
- [ ] Keyboard, focus, and axe checks pass in a real browser.
- [ ] No unsanitized HTML sinks; secrets absent from the bundle; CSP enforced.
- [ ] Core Web Vitals measured at p75; bundle budgets in CI.
- [ ] Error boundaries and error reporting in place; rollback tested.

## Implementation examples

With an action, from the Next.js example's `ProjectForm.tsx`: the action's state carries errors and the submitted values, and focus moves to the summary after a failed submission:

```tsx
const [state, formAction, pending] = useActionState(action, INITIAL_PROJECT_FORM);
useEffect(() => {
  if (errorCount > 0) summaryRef.current?.focus();
}, [state, errorCount]);
// ...
<input id={nameId} name="name" defaultValue={state.values.name}
  aria-invalid={errors.name !== undefined}
  aria-describedby={errors.name !== undefined ? `${nameId}-error` : undefined} />
<button type="submit" disabled={pending}>{pending ? "Creating…" : "Create project"}</button>
```

Without actions, the submit handler below blocks double submission, shows a pending state, and surfaces failure in a status region (from the tested `SignupForm.jsx` pattern):

```jsx
async function onSubmit(event) {
  event.preventDefault();
  if (pending) return;
  setPending(true);
  try {
    const result = await submit(values);
    if (result.errors) { setErrors(result.errors); queueMicrotask(() => summaryRef.current?.focus()); }
    else onSuccess();
  } catch {
    setStatus("We could not reach the server. Check your connection and try again.");
  } finally { setPending(false); }
}
```

Run the executable evidence with `npm ci && npm test` in `examples/frontend-a11y` and in `examples/nextjs`; see their READMEs ([frontend examples](../../examples/frontend-a11y/README.md), [Next.js example](../../examples/nextjs/README.md)).

## References

- [React documentation](https://react.dev/learn); checked 2026-12-08.
- [React: useActionState](https://react.dev/reference/react/useActionState).
- [React 19 upgrade guide](https://react.dev/blog/2024/04/25/react-19-upgrade-guide).
- [React: You might not need an effect](https://react.dev/learn/you-might-not-need-an-effect).
- [React: Rules of Hooks](https://react.dev/reference/rules/rules-of-hooks).
- [React: Accessibility](https://react.dev/learn/accessibility).
- [Testing Library: Guiding principles](https://testing-library.com/docs/guiding-principles).
- npm registry data for `react` (latest 19.3.1, published 2026-10-14), read 2026-12-08.

## Last reviewed

2026-12-08
