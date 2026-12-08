---
id: frontend.state-management-and-data-fetching
status: draft
owner: Frontend Standards Maintainer
last_reviewed: 2026-12-08
next_review: 2027-06-08
---
# State management and data fetching

## Objective

Keep each piece of state in the simplest place that works, fetch and cache server data predictably, and avoid races, stale views, and needless complexity.

## Scope

Covers classifying state, choosing where it lives, server-state caching, mutations, optimistic updates, cancellation and race handling, persistence, and URL state. Form details are in [forms and UI states](forms-and-ui-states.md); server data contracts are in [API design](../04-backend/api-design.md).

## Evidence

The requirements below are backed by [`examples/frontend-state`](../examples/frontend-state/README.md) (React 19.3.1 and TanStack Query 5.108.7; 32 tests, 40 of 40 deliberate bugs caught in the final run) and by the framework examples: cancellation and late answers in [Vue](../examples/vue/README.md) and [Angular](../examples/angular/README.md) (`httpResource`), and server-side loading in [Next.js](../examples/nextjs/README.md) and [SvelteKit](../examples/sveltekit/README.md). Where a statement is not exercised there, it says so.

## Engineering principles

- **Put state in the narrowest scope that needs it.** Promote it only when a second consumer appears.
- **Derive, do not copy.** If a value can be computed from other state, compute it; two sources of truth drift.
- **Server data is a cache, not state you own.** Treat it as remote data with freshness, invalidation, and error rules.
- **The URL is state too.** Anything a user should be able to bookmark, share, or reload belongs in the URL.

## Requirements

### Classify state, then place it

| Kind | Examples | Where it belongs |
| --- | --- | --- |
| Local UI state | Open/closed, input draft, hover | The component (`useState`, `ref`/`signal`, `$state`). |
| Shared UI state | Selected tab across siblings, sidebar open | Lift to the nearest common parent; use context or a small store only when prop passing becomes unmanageable. |
| URL state | Current page, filters, sort, search term, selected item id | Route params and query string; parse and validate on read. |
| Server state | Lists, records, permissions from the API | A data-fetching layer with caching (framework loader/Server Component, TanStack Query, SWR, RTK Query, Apollo, Angular `resource`/HttpClient with signals, Vue Query, SvelteKit `load`). |
| Form state | Field values, touched, errors | Native form state or the form library; reset on success. |
| Persisted client state | Theme, dismissed banners, drafts | `localStorage` or cookies with versioned keys; never secrets. |
| Global app state | Authenticated user summary, feature flags, locale | A small, typed store or context with a narrow API. |

- Do not reach for a global store (Redux, Pinia, NgRx, Zustand, a Svelte store) by default. Add one when state is truly shared across distant parts, changes often, and needs predictable updates or devtools. Pick one approach per application.
- Keep state serializable where practical (plain data), and model state as a discriminated union of statuses (`idle | loading | success | error`) rather than independent booleans that allow impossible combinations (`isLoading && isError`).

### Fetching server data

- Use the framework's data mechanism or a dedicated server-state library; do not hand-roll fetching in every component. Provide for: caching keyed by request, deduplication of identical in-flight requests, stale-while-revalidate, background refetch on focus or reconnect where appropriate, retries with backoff for idempotent reads only, and cancellation.
- Build query keys from the parsed, normalised parameters, so equal requests share one cache entry and one request in flight (tested: two components asking for the same search made one request).
- Set freshness deliberately. TanStack Query treats data as stale at once by default and retries failed queries three times; the example sets `staleTime` to 30 seconds, so a return within that time makes no request and a later return shows the cached data at once while it refetches (tested with fake timers).
- Retry reads only on failures that may pass (network errors, 408, 429, 5xx), at most a few times, with capped exponential backoff; wait as long as `Retry-After` asks on 429. Never retry 400, 401, 403, 404, 409 or 422, and do not retry mutations (the example's tests check each).
- Choose where to fetch: on the server for initial, SEO-relevant, or personalized data (loaders, Server Components, route handlers) to avoid client waterfalls; on the client for interactive, frequently changing, or user-triggered data. Avoid sequential request waterfalls; start independent requests together and prefetch on intent (hover or focus on a link).
- Validate responses at the boundary (a runtime schema such as Zod, Valibot, or generated types plus checks); do not assume a typed `fetch` result is correct. Handle unknown fields and missing optional fields.
- Set timeouts and handle `AbortSignal`. Treat 401 (redirect to sign in or refresh), 403, 404, 409, 429 (respect `Retry-After`), and 5xx explicitly.
- Never put secrets or long-lived tokens in client-readable storage or the URL. Prefer HttpOnly, Secure, SameSite cookies for session credentials; see [frontend security](frontend-security.md).

### Race conditions and cancellation

- Cancel or ignore responses for requests that are no longer relevant (the user navigated, typed a new search, changed a filter). Use `AbortController`, the library's cancellation, or a request-id guard so a slow earlier response cannot overwrite a newer one.
- Pass the library's signal to `fetch`. In TanStack Query 5.108.7 the request for the old key was aborted when the key changed only because the query function used the signal; without it the request runs on. Keying the cache by request is what stops the late answer from replacing newer results (tested).
- Make effects and subscriptions idempotent and clean them up on unmount; guard against double invocation in development modes that intentionally re-run effects.
- Debounce or throttle high-frequency inputs (search) and still apply the latest result only. A new search term resets the page to 1.

### Mutations and invalidation

- After a mutation, update or invalidate exactly the cached data it affects (by key or tag), then refetch; do not reload the world. Confirm what the server returned rather than assuming the optimistic value was accepted.
- Disable or guard repeated submissions; send idempotency keys for non-idempotent mutations where the API supports them.
- Invalidate by key prefix: in the example, creating a project refetches project searches and leaves the task list alone (tested).

### Optimistic updates

- Use optimistic updates only for low-risk, highly likely-to-succeed actions (toggle, reorder, mark as read) where instant feedback matters. Keep the previous value, apply the change, and on failure roll back and tell the user in text. Do not apply optimistically for payments, deletions that cannot be undone, or authorization-dependent actions.
- Reconcile with the server response and refetch on settle to remove drift.
- Before applying the change, cancel reads in flight for the same data; otherwise an older list can arrive afterwards and overwrite it (tested). The optimistic value appears after that cancellation, a microtask after the click.

### URL, history, and persistence

- Reflect shareable view state in the URL (`?q=term&sort=date&page=2`), validate and normalize on read (clamp page numbers, allowlist sort keys), and update with `replace` for continuous input and `push` for discrete navigation. Restore scroll and focus on back navigation where the framework supports it.
- Version persisted client state keys and migrate or discard old shapes; check stored values with a schema on read and on write, and discard what fails. Do not persist anything sensitive; remember storage is readable by any script on the origin and cleared by the user.
- Handle multiple tabs where state matters (the `storage` event or `BroadcastChannel`).

## Recommended practices

- Colocate fetching with the route that needs it and expose loading, error, and empty states from the same boundary (Suspense and error boundaries, `{#await}`, `@defer`, or route loaders).
- Prefetch the next likely route or data on hover, focus, or viewport entry, within a data budget.
- Keep reducers and selectors pure and unit tested; test state machines for impossible transitions.
- Instrument slow requests and error rates in the client (see [observability](../04-backend/observability.md)), without logging personal data.

## Implementation examples

Optimistic update with cancellation, rollback and reconciliation, from [`examples/frontend-state`](../examples/frontend-state/README.md):

```tsx
return useMutation({
  mutationFn: ({ task, done }: { task: Task; done: boolean }) => api.setTaskDone(task.id, done),
  onMutate: async ({ task, done }) => {
    await client.cancelQueries({ queryKey: taskKeys.all }); // an older read must not overwrite the change
    const previous = client.getQueryData<Task[]>(taskKeys.all);
    client.setQueryData<Task[]>(taskKeys.all, (tasks) => tasks?.map((t) => (t.id === task.id ? { ...t, done } : t)));
    return { previous };
  },
  onError: (_error, { task }, context) => {
    client.setQueryData(taskKeys.all, context?.previous);
    onFailure(task);
  },
  onSuccess: (saved) => {
    client.setQueryData<Task[]>(taskKeys.all, (tasks) => tasks?.map((t) => (t.id === saved.id ? saved : t)));
  },
  onSettled: () => client.invalidateQueries({ queryKey: taskKeys.all }),
});
```

Without a library, model status as a union and guard against stale responses (framework-neutral TypeScript, not executed here):

```ts
type Remote<T> =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "success"; data: T }
  | { status: "error"; message: string };

let latest = 0;
export async function search(term: string, set: (s: Remote<Result[]>) => void) {
  const id = ++latest;
  set({ status: "loading" });
  try {
    const res = await fetch(`/api/search?q=${encodeURIComponent(term)}`, { signal: AbortSignal.timeout(8000) });
    if (!res.ok) throw new Error(String(res.status));
    const data = parseResults(await res.json());     // validate at the boundary
    if (id === latest) set({ status: "success", data }); // ignore a stale response
  } catch (e) {
    if (id === latest) set({ status: "error", message: "Search failed. Try again." });
  }
}
```

The [frontend examples](../examples/frontend-a11y/README.md)' React form demonstrates a pending state that blocks double submits and a failure path that restores the form.

## Anti-patterns

- Copying props or server data into local state and trying to keep it in sync.
- A global store holding everything, including form drafts and server responses, with manual cache logic.
- Fetching in `useEffect` without cancellation, caching, or error handling; sequential waterfalls in nested components.
- Independent `isLoading` and `isError` booleans; unhandled promise rejections.
- Storing tokens or personal data in `localStorage`; trusting unvalidated URL parameters.
- Optimistic updates with no rollback.

## Security considerations

Never trust client state for authorization; the server re-checks every request. Do not render user-controlled URL parameters unencoded. Do not put credentials in URLs (they leak through history, logs, and `Referer`). Cached responses on shared devices and in service workers can expose personal data: apply `Cache-Control: no-store` for sensitive responses and clear client caches on sign out, before the session ends. In TanStack Query `queryClient.clear()` also aborts requests in flight, so a late answer cannot refill the cache (tested). See [frontend security](frontend-security.md).

## Performance considerations

Deduplicate and cache requests, avoid refetching on every render, prefetch within a budget, and avoid re-render storms from broad subscriptions (select the slice you need). Fetch on the server to cut round trips for first render. See [rendering and performance](rendering-and-performance.md).

## Testing requirements

- Test each status (loading, success, empty, error), cancellation and out-of-order responses, retries, and invalidation after mutation, with a mocked network at the boundary.
- Test URL parsing with malformed and hostile values.
- Test optimistic rollback and sign-out cache clearing.
- Use a fake network that holds each request until the test answers it, so tests choose the order of answers; use fake timers for debounce, freshness and `Retry-After`. [`examples/frontend-state`](../examples/frontend-state/README.md) does both.
- Not exercised in this repository: refetch on window focus or reconnect, service-worker caches, and two real tabs (the `storage` event is dispatched in jsdom).

## AI agent instructions

Identify the existing state and data-fetching approach before adding anything, and use it. Do not introduce a new store or fetching library without a reason. Handle loading, error, empty, cancellation, and stale-response cases in every data flow you write, and say how you tested them.

## Verification checklist

- [ ] State classified and placed in the narrowest suitable scope; derived values computed.
- [ ] Server data goes through the shared fetching layer with caching, cancellation, and validation.
- [ ] Out-of-order and aborted responses cannot overwrite newer state.
- [ ] Mutations invalidate the right data; optimistic updates roll back visibly.
- [ ] URL state validated; no sensitive data in URLs or client storage.

## References

- [TanStack Query: Important defaults and caching](https://tanstack.com/query/latest/docs/framework/react/guides/important-defaults); checked 2026-12-07.
- [React: Choosing the state structure](https://react.dev/learn/choosing-the-state-structure) and [You might not need an effect](https://react.dev/learn/you-might-not-need-an-effect).
- [MDN: AbortController](https://developer.mozilla.org/docs/Web/API/AbortController) and [AbortSignal.timeout()](https://developer.mozilla.org/docs/Web/API/AbortSignal/timeout_static).
- [MDN: Web Storage API](https://developer.mozilla.org/docs/Web/API/Web_Storage_API) and [Using HTTP cookies](https://developer.mozilla.org/docs/Web/HTTP/Guides/Cookies).
- [TanStack Query: Query cancellation](https://tanstack.com/query/latest/docs/framework/react/guides/query-cancellation) and [Optimistic updates](https://tanstack.com/query/latest/docs/framework/react/guides/optimistic-updates); checked 2026-12-08.
- npm registry data for `@tanstack/react-query` (5.108.7), read 2026-12-08.
- Executable evidence: [state and data-fetching example](../examples/frontend-state/README.md) and [frontend examples](../examples/frontend-a11y/README.md).

## Last reviewed

2026-12-08
