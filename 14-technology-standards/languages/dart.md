---
id: technology.language.dart
status: draft
owner: Mobile Standards Maintainer
last_reviewed: 2026-12-09
next_review: 2027-06-09
---
# Dart

## Version context

- Status on 2026-12-09 (Dart SDK archive, stable channel): **Dart 3.14.3** (2026-12-08) is the latest stable SDK. Flutter 3.50.2 (2026-12-04) bundles Dart 3.14.2, so a Flutter app uses the Dart that ships with its Flutter release, not a separately installed SDK. Dart ships a new minor release about every three months and supports only the latest stable release with fixes, so plan to follow it.
- Dart 3 is sound null safe only: code without null safety does not compile. Records, patterns, and the `sealed`, `final`, `base` and `interface` class modifiers arrived in 3.0; null-aware collection elements in 3.8; the formatter's "tall" style applies to packages whose language version is 3.7 or later.
- The `environment: sdk:` constraint in `pubspec.yaml` sets the minimum SDK and the language version of the package. Pin the exact SDK in CI (the setup step, or the Flutter tag for apps) and commit `pubspec.lock` for applications.
- Tested version: Dart 3.14.3 in CI, with `dart format`, `dart analyze --fatal-infos` and `package:test` 1.34.0 (see [language examples](../../examples/languages/README.md)). The [Flutter guide](../mobile/flutter.md) covers the framework; this page covers the language.

## Recommended architecture and structure

- One package per deployable unit or reusable library: `lib/` for public code, `lib/src/` for implementation that other packages must not import, `bin/` for command-line entry points, and `test/` mirroring `lib/`.
- Keep parsing, validation and decisions in pure functions over plain values, so they can be tested without I/O. Pass dependencies (HTTP clients, clocks, storage) through constructors; avoid top-level mutable state.
- Model results that can fail as a `sealed` class hierarchy and handle them with an exhaustive `switch`: leaving out a case is a compile error. Use exceptions for unexpected failures, not for validation results.

## Conventions

- Run `dart format --output=none --set-exit-if-changed .` and `dart analyze --fatal-infos` in CI. Enable the strict analyzer modes, which are off by default:

```yaml
analyzer:
  language:
    strict-casts: true      # no implicit downcast from dynamic
    strict-inference: true  # no silent inference to dynamic
    strict-raw-types: true  # List, not List<dynamic> by accident
```

- `jsonDecode` returns `dynamic`. With `strict-casts` every use must be checked: check shapes with patterns (`if (json case {'id': final String id})`) or `is` tests, never with `as` casts on data from outside. `Map.containsKey` tells a missing key from an explicit `null`; `map['key']` returns `null` for both. The shared vectors in the example include both cases.
- `String.length` counts UTF-16 code units, so an emoji counts 2. Use `runes.length` for user-visible limits (or `package:characters` for grapheme clusters). `String.trim()` removes Unicode white space, including U+00A0 and U+FEFF.
- `RegExp` follows JavaScript semantics; pass `unicode: true` for `\p{...}` classes and for `\s` to cover Unicode spaces.
- Prefer `final` locals and `const` constructors; mark classes `final` or `sealed` unless they are meant to be extended. Do not use `dynamic` or `!` to silence the type checker; each `!` is a runtime check that can throw.
- A `Future` that is neither awaited nor passed to `unawaited()` hides its errors. Enable the `unawaited_futures` and `discarded_futures` lints, and `cancel_subscriptions` and `close_sinks` for streams.

## Dependencies and security

- Pin direct dependencies, commit `pubspec.lock` for apps, and install with `dart pub get --enforce-lockfile` in CI, which fails when the lockfile does not satisfy `pubspec.yaml` or a package's content hash differs. Review `dart pub outdated` regularly; pub reports security advisories for the versions you use.
- Read untrusted bodies with a byte limit and a deadline. Cancel the `Stream` subscription when the limit is passed, otherwise an endless stream is read into memory; the example's `readAtMost` does this, and a test counts the bytes an endless stream served.
- `dart:io`'s `HttpClient` and `package:http` have no overall request deadline by default. Add `.timeout()`, and remember that a timed-out `Future` is not cancelled: the work continues, and its result must be ignored.
- Use `Random.secure()` for tokens, never `Random()`. Do not build shell commands from input: `Process.run(executable, [args])` does not use a shell unless `runInShell: true`.

## Testing and performance

- Use `package:test` (`dart test`). Run table-driven vectors as a loop of `test` calls so each case reports separately, and use `expectLater` with `throwsA(...)` for asynchronous failures.
- Test limits with endless or slow streams and short timeouts, not only with oversized finite inputs.
- Profile with Dart DevTools before optimizing; build strings with `StringBuffer` in loops and bytes with `BytesBuilder(copy: false)`.

## Deployment and anti-patterns

- Command-line tools and servers: `dart compile exe` produces a self-contained binary; run it as a non-root user in a minimal image. Flutter apps are built by the Flutter tool; see the [Flutter guide](../mobile/flutter.md).
- Anti-patterns: `as` casts on decoded JSON; `dynamic` parameters; `!` to silence null safety; `String.length` for user-visible limits; unawaited futures; subscriptions that are never cancelled; `Random()` for secrets; whole bodies read without a limit; catching `Object` or `Error` to carry on.

## Production readiness

- [ ] SDK pinned in CI and inside Dart's support window; `pubspec.lock` committed and enforced.
- [ ] `dart format`, `dart analyze --fatal-infos` with the strict modes, and tests pass in CI.
- [ ] Every decoded value is checked with patterns or `is`; no `as` on external data.
- [ ] Every outbound call has a deadline and a byte limit; late results are ignored.
- [ ] Futures and subscriptions are awaited, `unawaited`, or cancelled on purpose.

## Implementation example

From [`examples/languages/dart`](../../examples/languages/README.md): a missing key and an explicit `null` are told apart, and the result is a sealed type:

```dart
ParseResult parseCreateUser(Object? input) {
  if (input is! Map<String, Object?>) {
    return const Invalid([FieldError(r'$', 'not_object')]);
  }
  final errors = <FieldError>[];
  final email = switch (input.containsKey('email')) {
    false => const FieldError('email', 'required'),
    true => _parseEmail(input['email']), // null here is invalid_email
  };
  if (email is FieldError) errors.add(email);
  // ...
}
```

## References

- [Dart SDK archive](https://dart.dev/get-dart/archive) and [Dart SDK changelog](https://github.com/dart-lang/sdk/blob/main/CHANGELOG.md); checked 2026-12-09.
- [Dart language evolution](https://dart.dev/resources/language/evolution) and [sound null safety](https://dart.dev/null-safety).
- [Patterns](https://dart.dev/language/patterns) and [class modifiers](https://dart.dev/language/class-modifiers).
- [Customizing static analysis](https://dart.dev/tools/analysis) (strict modes) and [linter rules](https://dart.dev/tools/linter-rules).
- [dart pub get](https://dart.dev/tools/pub/cmd/pub-get) (`--enforce-lockfile`).
- [Effective Dart](https://dart.dev/effective-dart).
- Executable evidence: [language examples](../../examples/languages/README.md).

## Last reviewed

2026-12-09
