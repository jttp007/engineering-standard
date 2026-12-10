# React Native example

Executable evidence for the [React Native](../../14-technology-standards/mobile/react-native.md) guide. Two screens on React Native 0.88.2 and React 19.3.0: a project list and a form to create a project, with an API client, a request hook and a deep-link parser. There is no server and no native project (`ios/`, `android/`) here: the API is the contract used by the web examples, faked in tests, and the tests run in Jest with React Native's preset, not on a device.

## What it contains

| File | What it does |
| --- | --- |
| `src/api.ts` | The only module that calls the server: refuses a base address that is not HTTPS; a deadline built from `setTimeout` and `AbortController`, combined with the caller's signal; the access token from an injected `TokenSource` as a Bearer header; responses checked with Zod; failures turned into `network`, `timeout`, `http`, `unauthorized` or `invalid-response` errors with a message the UI can show; 422 field errors for name and budget only. The caller's own cancellation passes through unchanged. |
| `src/ApiContext.tsx` | Provides the API, so tests can provide a fake. |
| `src/useAsync.ts` | Loading, success and error states with one request in flight: `reload()` cancels the previous request, late answers from it are ignored, and unmounting cancels it. |
| `src/validation.ts` | The server's validation rules for fast feedback, with money in minor units. |
| `src/deepLinks.ts` | The only place incoming links are parsed: one anchored pattern for the verified `https://app.example.com` host and the `standardapp:` scheme, known routes only, and UUIDs for project IDs. It does not use the global `URL` class, which in React Native accepts anything. |
| `src/Button.tsx`, `src/styles.ts` | `Pressable` with `accessibilityRole="button"`, `accessibilityState` for disabled and busy, and a minimum touch target of 44 points. |
| `src/screens/ProjectsScreen.tsx` | Loading (a labelled activity indicator), error with Try again, empty, and a `FlatList` of links whose labels include name and budget. |
| `src/screens/NewProjectScreen.tsx` | Labelled fields with the field error as the accessibility hint; an error summary with the alert role that receives screen-reader focus; a status message announced for other failures; the button disabled and a second activation ignored (a ref, not only state) while pending; the request cancelled on unmount. |

## What the tests check

67 test cases, in Jest 29 with React Native Testing Library 14.1.1. `tests/setup.ts` fails any test that logs a `console.error`, so `act` warnings and updates after unmount fail the run.

| Test file | Checks |
| --- | --- |
| `tests/validation.test.ts` (12) | The validation rules and minor-unit conversion. |
| `tests/api.test.ts` (7) | HTTPS only; the token as a Bearer header, and none without a token; schema failures are errors, not data; 401 as `unauthorized` and other statuses as `http`; the request body and 422 field errors; network failure and deadline told apart; the caller's cancellation passes through. |
| `tests/useAsync.test.tsx` (4) | Loading to success; API and generic error messages; reload cancels the earlier request and ignores its late answer and late failure; unmounting cancels without later state updates. |
| `tests/ProjectsScreen.test.tsx` (6) | A labelled loading indicator, then projects with budgets; the error as an alert with a retry; the empty state; real buttons and links to a project and to the form; 44-point touch targets; leaving cancels the request. |
| `tests/NewProjectScreen.test.tsx` (6) | Local validation, then screen-reader focus on the summary; the parsed input sent; server field errors in the same summary; other failures announced and old field errors cleared; the button disabled and a second activation in the same frame ignored; leaving cancels the request and reports nothing. |
| `tests/deepLinks.test.ts` (27) | Six accepted links, nineteen rejected ones (other hosts and look-alikes, user information, ports, `http`, encoded slashes, unknown routes, bad IDs, over-long links), and two tests that record how React Native's own `URL` behaves. |
| `tests/sourceRules.test.ts` (5) | No `AsyncStorage`, `http://` addresses, `console.log` or `Touchable*` components in `src/`. |

## Run it

Node.js 22.13 or newer.

```bash
cd examples/react-native
npm ci
npm audit --omit=dev
npm run typecheck
npm run test:unit
```

## Recorded result

On 2026-12-09 on Windows 11 with Node.js 24.22.3, React Native 0.88.2, React 19.3.0, `@react-native/jest-preset` 0.88.2, Jest 29.7.0, React Native Testing Library 14.1.1, `test-renderer` 1.3.3, Zod 4.6.7 and TypeScript 6.0.3: all 67 test cases passed and the type check reported no errors. CI runs the same steps on Node.js 22 on Linux.

`npm audit --omit=dev` reports no vulnerabilities. The full `npm audit` reports 20 moderate findings, all through `glob` 7.2.3 (GHSA-c6wh-w8c3-cv3g) in Jest 29's own dependencies, which are development-only. Jest 30 was tried and did not help: the 0.88 preset still brings `babel-jest` 29, which keeps the same `glob`. CI therefore audits production dependencies only; revisit when the preset moves to Jest 30.

Twenty-six deliberate bugs were run against the tests; 25 were caught. The survivor, allowing `/` inside the ID part of the deep-link pattern, is equivalent: the UUID check that follows rejects any ID with a slash.

Findings from writing the tests:

- React Native's global `URL` is a partial implementation: it does not throw on invalid input, and it returns an empty hostname for custom schemes. Two tests record this, so they fail when React Native changes it and the parser can be revisited.
- Two taps in one frame cannot be sent with two awaited `fireEvent.press` calls, which re-render in between, and running them concurrently overlaps `act` calls. The test calls the host `onClick` twice inside one `act`, which is how two taps before a re-render arrive.
- React Native's Jest setup replaces `AccessibilityInfo` with `jest.fn` mocks that keep their calls across tests; restoring spies does not clear them, so the setup clears all mocks after each test.

## Limits

- No device, simulator or native build: layout, gestures, real screen readers and native modules are not exercised. Use Detox or Maestro and manual VoiceOver and TalkBack passes for those.
- No navigation library, secure-storage library or Expo; the token source is an interface.
- Only React Native 0.88.2 was run; 0.89 was released on the day of this review and was not tested.
