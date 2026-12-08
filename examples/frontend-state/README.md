# Frontend state and data-fetching example

Executable evidence for [state management and data fetching](../../03-frontend/state-management-and-data-fetching.md). A small React 19.3.1 module set on TanStack Query 5.108.7: a project search whose filters live in the URL, a task list with optimistic updates, persisted preferences, and sign-out. There is no server and no browser run: a fake `fetch` holds every request until the test answers it, so tests decide the order in which answers arrive.

## What it contains

| File | What it does |
| --- | --- |
| `src/api.ts` | The network boundary: every response checked with Zod, an `AbortSignal` on every read, IDs encoded into paths, an `Idempotency-Key` on project creation, and failures as `ApiError` with the status and `Retry-After`. |
| `src/query-client.ts` | Defaults: data fresh for 30 seconds, kept 5 minutes after its last user; reads retried at most twice and only on network errors, 408, 429 and 5xx, with capped exponential backoff or the server's `Retry-After`; mutations never retried. |
| `src/url-state.ts` | Search text, sort and page parsed from the query string on every read (sort from an allow-list, page as 1–4 digits clamped to 1–1000, text trimmed and capped), written in one canonical order without defaults; `replaceState` for typing, `pushState` for page changes. |
| `src/projects.tsx` | The search: query keys from the parsed parameters, the signal passed to `fetch`, the previous page kept on screen while the next loads (`keepPreviousData`, with `aria-busy`), typing debounced by 300 ms and reset to page 1, Back and Forward followed through `popstate`. Creating a project invalidates project searches only. |
| `src/tasks.tsx` | Optimistic "done" toggles: cancel reads in flight, keep the previous list, apply the change, roll back with a message on failure, keep the server's returned task on success, refetch on settle. |
| `src/preferences.ts` | Preferences under a versioned key (`prefs:v2`) with a schema on read and on save, migration from the old `prefs` shape, invalid values discarded, and other tabs' changes heard through the `storage` event. |
| `src/session.ts` | Sign-out drops the whole query cache before the session ends. |

## What the tests check

32 test cases with Vitest 5.1.2, jsdom and Testing Library.

| Test file | Checks |
| --- | --- |
| `tests/url-state.test.ts` (7) | Defaults; valid values kept; sort keys off the allow-list replaced (including `__proto__` and `constructor`); page numbers clamped, and `0`, negatives, fractions, `1e3`, text and very long numbers rejected; text trimmed and capped, markup kept as text; repeated parameters; one canonical form that round-trips. |
| `tests/query-client.test.ts` (6) | Which failures are retried and how often; the backoff steps and cap; a real wait for `Retry-After: 5` (fake timers); a mutation not retried after a 503; an answer that fails the schema is an error. |
| `tests/projects.test.tsx` (8) | Loading then results, with an equal request from a second component shared; debounced typing that fetches only the final term and replaces the history entry; the earlier term's request aborted and its late answer unable to replace newer results; a page change pushes a history entry, keeps the old page visible while loading, and Back restores it from the cache without a request; a new term resets to page 1; fresh data served from the cache without a request, stale data shown at once while it refetches; an error with a retry, and no retry for 404; creation with an idempotency key that refetches project searches but not tasks. |
| `tests/tasks.test.tsx` (4) | The change shown before the server answers, then the server's version kept and the list refetched; the task ID encoded; rollback with a text message on failure; a read in flight aborted so an older list cannot overwrite the change. |
| `tests/preferences.test.ts` (6) | Defaults; the versioned key; migration from the old shape; invalid JSON and values outside the schema discarded; saving checked against the schema, with extra fields dropped; changes from other tabs, other keys ignored, and unsubscribing. |
| `tests/session.test.tsx` (1) | Sign-out empties the cache before the session ends and aborts the request in flight; the next render loads afresh and shows nothing of the previous user's data. |

## Run it

Node.js 22.18 or newer.

```bash
cd examples/frontend-state
npm ci
npm audit
npm run typecheck
npm test
```

## Recorded result

On 2026-12-08 in a Linux container with Node.js 22.23.5, React 19.3.1, TanStack Query 5.108.7, Zod 4.6.7, Vitest 5.1.2, jsdom 31.0.1, Testing Library 16.3.3 and TypeScript 7.0.2, all 32 test cases passed, `tsc --noEmit` reported no errors, and `npm audit` reported no vulnerabilities.

What the tests showed about TanStack Query 5.108.7:

- When the query key changes, the request for the old key is aborted, but only because the query function passes the signal to `fetch`; the documentation describes cancellation for queries that become "out-of-date or inactive" and says nothing is cancelled when the signal is not used. A late answer for the old key goes to the old key's cache entry, so it cannot replace the new results either way.
- `queryClient.clear()` aborts requests in flight as it removes each query. A separate `cancelQueries()` before it changed nothing a test could see, and was removed.
- The optimistic change appears after `onMutate`'s `await cancelQueries()`, a microtask later, not in the same render as the click; tests wait for it before the server answers.

Forty-one deliberate bugs were run against the tests. The first run caught 38. Two survivors led to new tests (the task ID left unencoded, and the page number kept when the search term changes). The third, removing `cancelQueries()` before `clear()`, changed nothing because `clear()` cancels, so that line was removed and the bug dropped. In the final run all 40 were caught.

## Limits

- No browser, no server and no real network: focus refetching, reconnect refetching and service-worker caches are not exercised.
- One library (TanStack Query for React); SWR, RTK Query, Apollo and the framework loaders are not compared.
- Multi-tab behaviour is tested by dispatching `storage` events, not with two real tabs.
