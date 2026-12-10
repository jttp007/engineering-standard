---
id: technology.mobile.react-native
status: draft
owner: Mobile Standards Maintainer
last_reviewed: 2026-12-09
next_review: 2027-06-09
---
# React Native

This guide adds what is specific to React Native. The [React](../frontend/react.md) and [TypeScript](../languages/typescript.md) guides apply as written to components, hooks and types; the [accessibility](../../03-frontend/accessibility-and-semantic-html.md), [forms and UI states](../../03-frontend/forms-and-ui-states.md) and [state management](../../03-frontend/state-management-and-data-fetching.md) standards apply with the native equivalents named below.

## Version context

Checked 2026-12-09:

- **Releases.** React Native ships a minor release about every two months and maintains the latest three minor series. **0.89.0** was released on 2026-12-09 and **0.88** (latest patch 0.88.2, 2026-12-07) are Active, **0.87** is End of Cycle (fewer patches), and 0.86 and older are Unsupported. Upgrade at least once per release train so the app never runs on an unsupported series. React Native 0.88 has no user-facing breaking changes; the 0.88 release post announced Swift Package Manager as the iOS default for 0.89, with CocoaPods as an opt-out.
- **React.** Each release pins its renderer: 0.88 and 0.89 require `react` 19.3 (`^19.3.0`), and the app installs the exact version the release's template uses (19.3.0 for 0.88). React Native does not use `react-dom`.
- **Runtime.** Current releases run on the New Architecture (Fabric, TurboModules), and Hermes V1 has been the default engine since 0.84. 0.89 needs Node.js `^22.13.0 || ^24.3.0 || >=26` to build.
- **Frameworks.** The React Native documentation recommends starting with a framework; Expo is the common one. Expo SDK 58 (`expo` 58.1.2, latest on 2026-12-09) bundles React Native 0.88.2 and React 19.3.0; SDK 59 is in preview. A framework constrains the React Native version: upgrade through the framework, not around it.
- **Stores.** Since 2026-04-28 App Store Connect accepts only builds made with Xcode 26 or later and an iOS 26 SDK; from 2026-09-09 iOS apps must target iOS 13 or later. Google Play requires new apps and updates to target Android 16 (API level 36) from 2026-08-31, and existing apps to target at least API level 35. The 0.88 post notes that the iOS 27 SDK will require the UIScene lifecycle, which 0.88 supports for a single scene. Check both store pages before each release; the dates move every year.
- The tested example is [`examples/react-native`](../../examples/react-native/README.md): screens, an API client, a hook and a deep-link parser on React Native 0.88.2 and React 19.3.0, tested with Jest and React Native Testing Library 14.1.1.

## Recommended architecture and structure

- Organize by feature as in the React guide. Put every call to the server in one API module that applies a deadline, accepts an `AbortSignal`, adds the access token, parses responses with a schema, and turns failures into a small set of error kinds the UI can show. Provide it through context so screen tests can pass a fake.
- Treat the server as a contract with clients you cannot update: installed apps keep running old versions for months. Version the API, keep fields backward compatible, parse every response with a schema, and plan a forced-upgrade path (a minimum supported version the server can announce).
- Give every data view loading, error with retry, empty, and success states. Cancel the request in flight when the user reloads or leaves the screen, and ignore late answers.
- Keep native modules few and owned. Prefer maintained libraries that support the New Architecture; every native dependency adds build, upgrade and security work on two platforms.

```text
src/
  api.ts                the only module that calls the server
  ApiContext.tsx        provides the API, so tests can pass a fake
  useAsync.ts           one request in flight, late answers ignored
  deepLinks.ts          the only place incoming links are parsed
  screens/              one component per screen
  Button.tsx, styles.ts shared controls with touch targets of 44 points or more
```

## Conventions and dependencies

- Pin `react-native`, `react` and every `@react-native/*` package to the release you build; commit the lockfile; use `npm ci`. Upgrade one minor release at a time with the React Native Upgrade Helper (or the framework's upgrade command), and read each release's breaking-change list.
- TypeScript with `strict`, `noUncheckedIndexedAccess` and `exactOptionalPropertyTypes`, extending `@react-native/typescript-config`. Type refs with the instance types React Native exports (`HostInstance`, `TextInputInstance`); typing a ref as `View` or `TextInput`, as older examples do, no longer compiles on 0.88.
- Use `Pressable` for touch targets, not `Touchable*`, and one shared button that sets `accessibilityRole="button"`, `accessibilityState` (`disabled`, `busy`) and a minimum size of 44 by 44 points (Apple's minimum; Android recommends 48 dp).
- Guard form submission with a ref as well as the disabled state: two activations can arrive before React re-renders the disabled button. The example's test sends two in one frame and fails without the ref.
- Keep `console.log` out of shipped code; device logs are readable by other tools and by anyone holding the device.
- The 0.88 template still pins ESLint 8, which is past its end of life; run the React hooks and accessibility rules with a supported ESLint and a flat config rather than staying on the template's version.

## Security requirements

Map these to [OWASP MASVS](https://mas.owasp.org/MASVS/) when you need a checklist.

- **Everything in the bundle is public.** The JavaScript bundle and native resources can be extracted from any installed app. API keys there are identifiers, not secrets. With Expo only variables prefixed `EXPO_PUBLIC_` are inlined, and they are public too. Keep secrets on the server.
- **Tokens.** Store access and refresh tokens in the Keychain (iOS) or Keystore-backed storage (Android), through a library such as `expo-secure-store` or `react-native-keychain`. Never use `AsyncStorage` for tokens: it is unencrypted. Clear tokens on sign-out and on a 401. The example reads the token through an injected `TokenSource`, and a test rejects any `AsyncStorage` use in `src/`.
- **Transport.** HTTPS only: the example's API client refuses an `http://` base URL, and the platforms refuse cleartext by default (App Transport Security on iOS, cleartext traffic off by default on Android since API level 28); do not add exceptions in release builds. Consider certificate pinning only with a rotation plan, because a pin that cannot be updated locks users out.
- **Deep links are untrusted input.** Any app or web page can open one. Accept only your scheme and verified hosts (universal links on iOS and App Links on Android, which other apps cannot claim, unlike custom schemes), only known routes, and IDs in the expected shape. A link may open a screen; it must never perform an action by itself. Do not parse links with the global `URL` class: React Native's `URL` is a partial, regex-based implementation that accepts any string without throwing and returns an empty hostname for custom schemes, and the example's tests show both. The example matches links with one anchored pattern and tests look-alike hosts, user information, ports, encoded slashes and over-long links.
- **WebViews.** Load only your own origins in `react-native-webview`, keep JavaScript off unless needed, and never expose native functions to pages you do not control.
- **Server authority.** Hidden buttons and client checks are conveniences; the API authorizes every request.

## Testing strategy

- Jest with `@react-native/jest-preset` and React Native Testing Library. RNTL 14 needs React 19, React Native 0.78 or later and Node.js `^22.13.0 || >=24`; `render`, `fireEvent` and `act` are asynchronous and must be awaited, and the `test-renderer` minor line must match the React minor (1.3 for React 19.3). The 0.88 preset depends on Jest 29.
- Query by role and accessible name (`getByRole('button', { name: 'Create project' })`, `getByLabelText`) as on the web. Check `accessibilityState`, the hints that carry field errors, and that the focus event reaches the error summary (`AccessibilityInfo.sendAccessibilityEvent(ref, 'focus')`).
- Fail tests on any `console.error`, so `act` warnings and state updates after unmount break the build. React Native's Jest setup already mocks modules such as `AccessibilityInfo` with `jest.fn`, and restoring a spy on them keeps earlier calls, so clear mocks between tests.
- Component tests do not exercise native code, layout, real screen readers or gestures. Add end-to-end tests on simulators and devices (Detox or Maestro), and manual VoiceOver and TalkBack passes before release.

## Performance considerations

- Use `FlatList` (or a recycling list such as FlashList) for anything longer than a screen, with a stable `keyExtractor`; never a `ScrollView` with `map` for long lists.
- Profile release builds on a low-end Android device, not the simulator in debug mode. Watch JavaScript-thread frame drops, startup time and memory.
- Keep work off the JavaScript thread during animations (Reanimated worklets or native-driven animations); memoize only after profiling, as in the React guide.

## Deployment standards

- Build release artifacts in CI from a clean checkout: signed Android App Bundles and iOS archives, with signing keys in the platform's secret store, never in the repository. Keep the Android upload key and the Apple distribution certificate recoverable.
- Ship to internal testing tracks (TestFlight, Play internal testing) first, then a staged rollout. Over-the-air JavaScript updates (for example EAS Update) must stay within the store rules: they may fix and adjust, not change the app's purpose, and they must target a compatible native runtime version.
- Upload source maps and native symbol files to the crash reporter; do not ship them in the app.
- Gate releases on the type check, tests, dependency audit, an end-to-end smoke test on both platforms, and the store requirements above.

## Common anti-patterns

- Secrets or private API keys in the bundle or in `EXPO_PUBLIC_` variables.
- Tokens in `AsyncStorage`; tokens or personal data in logs.
- Deep links that perform actions, or that are parsed with the global `URL` class.
- Requests without a deadline, cancellation or response schema; data views without error and empty states.
- `TouchableOpacity` with no role or label; touch targets smaller than 44 points; text that cannot grow with the system font size.
- Staying on an unsupported React Native series because the upgrade looks large; it only grows.

## Production readiness checklist

- [ ] React Native on an Active or End of Cycle series; `react` matches the release; lockfile committed.
- [ ] Builds meet the current App Store SDK and Google Play target API requirements.
- [ ] No secrets in the bundle; tokens in Keychain or Keystore; HTTPS only, with no cleartext exceptions in release.
- [ ] Deep links limited to verified hosts, known routes and validated IDs; none performs an action.
- [ ] Type check, Jest tests and dependency audit in CI; end-to-end tests on both platforms before release.
- [ ] Every screen has loading, error, empty and success states; requests have deadlines and are cancelled on leave.
- [ ] Controls have roles, labels and 44-point targets; VoiceOver and TalkBack checked by hand.
- [ ] Source maps and symbols uploaded to the crash reporter; staged rollout and a minimum-version mechanism in place.

## Implementation examples

From [`examples/react-native`](../../examples/react-native/README.md). A deadline that does not depend on `AbortSignal.timeout` or `AbortSignal.any`, combined with the caller's signal:

```ts
const controller = new AbortController();
let timedOut = false;
const timer = setTimeout(() => { timedOut = true; controller.abort(); }, timeoutMs);
const onAbort = () => controller.abort();
signal?.addEventListener('abort', onAbort);
try {
  return await fetchImpl(`${baseUrl}${path}`, { ...init, headers, signal: controller.signal });
} catch (error) {
  if (signal?.aborted) throw error; // the caller cancelled: not an error to show
  if (timedOut) throw new ApiError('timeout', 'The server took too long to answer.');
  throw new ApiError('network', NETWORK_MESSAGE);
} finally {
  clearTimeout(timer);
  signal?.removeEventListener('abort', onAbort);
}
```

Deep links matched with one anchored pattern:

```ts
const LINK = /^(?:https:\/\/app\.example\.com|standardapp:\/)\/projects(?:\/([^/?#]+))?\/?(?:[?#][^]*)?$/;
```

## References

- [React Native releases overview](https://reactnative.dev/releases/overview) (support policy and schedule); checked 2026-12-09.
- [React Native 0.88 release post](https://reactnative.dev/blog/2026/10/19/react-native-0.88) and [0.84 release post](https://reactnative.dev/blog/2026/02/11/react-native-0.84) (Hermes V1 by default).
- [React Native accessibility](https://reactnative.dev/docs/accessibility) and [security](https://reactnative.dev/docs/security).
- [React Native Testing Library](https://callstack.github.io/react-native-testing-library/) (version 14 migration notes ship in the package's `docs/guides/migration-v14.md`).
- [Expo documentation](https://docs.expo.dev/), including [environment variables](https://docs.expo.dev/guides/environment-variables/).
- [Apple upcoming requirements](https://developer.apple.com/news/upcoming-requirements/) and [Google Play target API level requirements](https://developer.android.com/google/play/requirements/target-sdk); checked 2026-12-09.
- [OWASP MASVS](https://mas.owasp.org/MASVS/).
- npm registry data for `react-native` (0.89.0, 0.88.2), `expo` (58.1.2) and `@testing-library/react-native` (14.1.1), read 2026-12-09.
- [React Native example](../../examples/react-native/README.md)

## Last reviewed

2026-12-09. Versions checked on that date; the example ran with React Native 0.88.2, React 19.3.0, Jest 29.7.0, React Native Testing Library 14.1.1 and Node.js 24.22.3 locally (Node.js 22 in CI). Review again when 0.90 is released (scheduled for 2027-02-08).
