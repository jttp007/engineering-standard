---
id: technology.mobile.flutter
status: draft
owner: Mobile Standards Maintainer
last_reviewed: 2026-12-09
next_review: 2027-06-09
---
# Flutter

This guide covers the Flutter framework. The [Dart guide](../languages/dart.md) covers the language, analyzer settings and packages; the [accessibility](../../03-frontend/accessibility-and-semantic-html.md), [forms and UI states](../../03-frontend/forms-and-ui-states.md) and [state management](../../03-frontend/state-management-and-data-fetching.md) standards apply with the Flutter equivalents named below.

## Version context

Checked 2026-12-09:

- **Releases.** Flutter 3.50 was released on 2026-11-11; the current stable release is **3.50.2** (2026-12-04), which bundles Dart 3.14.2. Flutter ships a stable release about once a quarter, and hotfixes go to the current stable release only, so plan to move to each new stable release within its quarter.
- **Toolchain.** The Flutter SDK includes its Dart SDK: pin the Flutter release (a tag of the `flutter/flutter` repository, or a version manager such as FVM) rather than Dart. Set `environment: flutter: '>=3.50.0'` and the matching Dart constraint in `pubspec.yaml`.
- **Material and Cupertino are packages now.** `package:flutter/material.dart` is deprecated (since 3.47) in favour of the `material_ui` package from flutter.dev (1.13.0 on 2026-12-07), and the Cupertino widgets moved to `cupertino_ui` the same way. Add `material_ui` to `pubspec.yaml` and import `package:material_ui/material_ui.dart`; `dart fix --apply --code=migrate_design_widgets` rewrites the imports. With `--fatal-infos`, the old import fails analysis. In `flutter_test`, `containsSemantics` is deprecated in favour of `isSemantics`.
- **Other deprecations to know.** In 3.50, `SemanticsService.announce` is deprecated in favour of `sendAnnouncement`, and Android itself deprecates announcements; prefer live regions (`Semantics(liveRegion: true)`) and focus changes, which work on both platforms.
- **Stores.** Since 2026-04-28 App Store Connect accepts only builds made with Xcode 26 or later and an iOS 26 SDK; from 2026-09-09 iOS apps must target iOS 13 or later. Google Play requires new apps and updates to target Android 16 (API level 36) from 2026-08-31, and existing apps to target at least API level 35. Check both store pages before each release.
- The tested example is [`examples/flutter`](../../examples/flutter/README.md): pages, an API client and a deep-link parser on Flutter 3.50.2 with `material_ui` 1.13.0 and `package:http` 1.6.0, tested with `flutter_test`.

## Recommended architecture and structure

- Organize by feature. Keep validation, parsing and decisions in plain Dart (no widgets) so they run in fast unit tests. Put every call to the server behind an interface (`ProjectsApi`) with one implementation that applies a deadline, adds the access token, checks the response shape and turns failures into a small set of error kinds; pages take the interface, so widget tests pass a fake.
- Pick one state-management approach for the app and document it. Start with `StatefulWidget`, `ChangeNotifier` and `ValueListenableBuilder` from the SDK; adopt a package (Provider, Riverpod, Bloc) when sharing state across many screens needs it, not by default.
- Give every data view loading, error with retry, empty and success states. A `Future` cannot be cancelled, so number each load and drop answers from older loads and answers that arrive after `dispose` (check `mounted`). The example's `ProjectsPage` does this.
- Treat the server as a contract with old clients: installed apps keep running old versions. Version the API, keep fields backward compatible, check every response, and plan a minimum-supported-version mechanism.
- Keep platform channels and plugins few and owned; each plugin adds native code on every platform you ship.

```text
lib/
  main.dart                 configuration and the real API client
  src/api.dart              the only code that calls the server
  src/validation.dart       pure functions, no widgets
  src/deep_links.dart       the only place incoming links are parsed
  src/projects_page.dart    loading, error, empty and data states
  src/new_project_page.dart form with an error summary
test/                       unit tests and widget tests with a fake API
```

## Conventions and dependencies

- Format with `dart format`, analyze with `flutter analyze --fatal-infos` using `flutter_lints` plus the strict analyzer modes from the Dart guide, and test with `flutter test`.
- Pin direct dependencies, commit `pubspec.lock`, and install with `flutter pub get --enforce-lockfile` in CI. Prefer packages from verified publishers that support every platform you ship; read the changelog before upgrading.
- Use Material (`material_ui`) or Cupertino (`cupertino_ui`) widgets, which carry semantics. Pin those packages like any other dependency: they now release separately from Flutter. When you build a control from `GestureDetector` or `InkWell`, wrap it in `Semantics(button: true, label: ...)` and give it a tap target of at least 48 by 48 logical pixels (Material's minimum; Apple asks for 44 points).
- Label every field with `InputDecoration.labelText` and show its error with `errorText`, which screen readers read with the field. Lay out with flexible widgets so text can grow to at least twice its size without clipping.
- Guard form submission with a flag as well as the disabled button: a second tap can arrive in the same frame, before the rebuild. The example's test taps twice in one frame.
- Remember that `dispose` must release controllers, focus nodes and subscriptions the state created.

## Security requirements

Map these to [OWASP MASVS](https://mas.owasp.org/MASVS/) when you need a checklist.

- **Everything in the app is public.** Values passed with `--dart-define` and assets are compiled into the app and can be read by anyone who unpacks it. Use them for configuration such as the API address, never for secrets. Obfuscation (`--obfuscate`) slows reading; it does not hide secrets.
- **Tokens.** Store tokens in the Keychain (iOS) or Keystore-backed storage (Android), for example with `flutter_secure_storage`, behind an interface such as the example's `TokenStore`. Never use `shared_preferences` for tokens: it is plain storage. Clear tokens on sign-out and on a 401.
- **Transport.** HTTPS only: the example's client refuses a non-HTTPS base address, and the platforms refuse cleartext by default; do not add exceptions in release builds. Pin certificates only with a rotation plan.
- **Deep links are untrusted input.** Accept only your scheme and verified hosts (universal links on iOS and App Links on Android), only known routes, and IDs in the expected shape; reject user information and ports. A link may open a screen; it must never perform an action by itself. Parse with `Uri.tryParse` and match `pathSegments` with a `switch`: `pathSegments` are decoded, so check each segment's shape, as the example's tests do with an encoded slash.
- **WebViews.** Load only your own origins, keep JavaScript off unless needed, and do not expose JavaScript channels to pages you do not control.
- **Server authority.** The API authorizes every request; hidden buttons are not access control.

## Testing strategy

- Unit tests for validation, parsing and the API client (with `MockClient` from `package:http/testing.dart`); widget tests for pages with a fake API whose answers the test completes, so loading, error, retry and late answers are tested on purpose.
- Find widgets the way users and assistive technology do: `find.bySemanticsLabel`, `find.widgetWithText`. Semantics are built only while something uses them, so call `tester.ensureSemantics()` before semantics finders and dispose the handle at the end of the test.
- Check accessibility guidelines in widget tests: `expectLater(tester, meetsGuideline(androidTapTargetGuideline))`, `iOSTapTargetGuideline`, `labeledTapTargetGuideline` and `textContrastGuideline`. Also pump with a text scale of 2 and check that nothing overflows (an overflow is a test failure).
- Widget tests do not run platform code, real screen readers or real devices. Add `integration_test` runs on emulators and devices, and manual VoiceOver and TalkBack passes, before release. Golden tests are useful for visual regressions but depend on fonts and platform; run them in one pinned environment.

## Performance considerations

- Use `ListView.builder` (or slivers) for long and unbounded lists; never build all children of a long list at once.
- Use `const` constructors where possible and keep `build` methods free of work such as parsing or sorting. Split large widgets so a state change rebuilds only what changed.
- Profile in profile mode on a real low-end device with Flutter DevTools; debug mode is not representative. Watch frame times (jank), shader compilation on first run, startup time and memory.
- Move heavy computation off the UI isolate with `compute` or `Isolate.run`.

## Deployment standards

- Build release artifacts in CI from a clean checkout with the pinned Flutter release: `flutter build appbundle` for Google Play and `flutter build ipa` for the App Store, with signing keys in the platform's secret store, never in the repository.
- Build with `--obfuscate --split-debug-info=<dir>` and upload the symbol files to the crash reporter, so stack traces can be read; do not ship the symbols.
- Ship to TestFlight and Play internal testing first, then a staged rollout. Flutter has no store-approved way to replace Dart code over the air in release builds; every change goes through a store release, so keep a minimum-version mechanism ready.
- Gate releases on format, analyze, tests, an integration smoke test on both platforms and the store requirements above.

## Common anti-patterns

- Secrets in `--dart-define`, assets or source.
- Tokens in `shared_preferences`; tokens or personal data in logs (`print` and `debugPrint` reach the device log).
- `setState` after `await` without checking `mounted`; answers from an old request overwriting a newer one.
- Requests without a deadline or response checks; data views without error and empty states.
- Custom controls from `GestureDetector` without semantics; tap targets under 48 logical pixels; fixed heights that clip enlarged text.
- Importing the deprecated `package:flutter/material.dart` in new code.
- `SemanticsService.announce` for status messages instead of live regions; staying on an old Flutter release because upgrades look large.

## Production readiness checklist

- [ ] Flutter pinned to the current stable release in CI; `pubspec.lock` committed and enforced.
- [ ] Builds meet the current App Store SDK and Google Play target API requirements.
- [ ] No secrets in the app; tokens in Keychain or Keystore; HTTPS only, with no cleartext exceptions in release.
- [ ] Deep links limited to verified hosts, known routes and validated IDs; none performs an action.
- [ ] `dart format`, `flutter analyze --fatal-infos` and `flutter test` in CI, including accessibility guideline checks and a text scale of 2.
- [ ] Every page has loading, error, empty and success states; late answers are dropped.
- [ ] VoiceOver and TalkBack checked by hand; integration tests on both platforms.
- [ ] Obfuscation symbols uploaded to the crash reporter; staged rollout and a minimum-version mechanism in place.

## Implementation examples

From [`examples/flutter`](../../examples/flutter/README.md). Deep links matched by segments, after the scheme and host are checked:

```dart
return switch (segments.where((segment) => segment.isNotEmpty).toList()) {
  ['projects'] => const ProjectsRoute(),
  ['projects', 'new'] => const NewProjectRoute(),
  ['projects', final id] when _uuid.hasMatch(id) => ProjectRoute(id.toLowerCase()),
  _ => null,
};
```

A load that ignores answers from older loads and answers after the page is gone:

```dart
Future<void> _load() async {
  final generation = ++_generation;
  _View next;
  try {
    next = _Loaded(await widget.api.listProjects());
  } on ApiException catch (error) {
    next = _Failed(error.message);
  } on Exception {
    next = const _Failed('Something went wrong.');
  }
  if (!mounted || generation != _generation) return;
  setState(() => _view = next);
}
```

## References

- [Flutter release notes](https://docs.flutter.dev/release/release-notes) and [SDK archive](https://docs.flutter.dev/install/archive); checked 2026-12-09.
- [Flutter accessibility](https://docs.flutter.dev/ui/accessibility-and-internationalization/accessibility) and [testing](https://docs.flutter.dev/testing/overview).
- [Flutter deep linking](https://docs.flutter.dev/ui/navigation/deep-linking) and [obfuscating Dart code](https://docs.flutter.dev/deployment/obfuscate).
- [Flutter performance best practices](https://docs.flutter.dev/perf/best-practices).
- [`material_ui` package](https://pub.dev/packages/material_ui) and its migration notes; read 2026-12-09.
- [Apple upcoming requirements](https://developer.apple.com/news/upcoming-requirements/) and [Google Play target API level requirements](https://developer.android.com/google/play/requirements/target-sdk); checked 2026-12-09.
- [OWASP MASVS](https://mas.owasp.org/MASVS/).
- [Dart guide](../languages/dart.md) and [Flutter example](../../examples/flutter/README.md).

## Last reviewed

2026-12-09. Versions checked on that date. The example runs in CI on Flutter 3.50.2 (commit `7ba05ddf9b7af365a5d690bd7c42718d74a17a75`); it was not run locally. Review again with the next stable release.
