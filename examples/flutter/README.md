# Flutter example

Executable evidence for the [Flutter](../../14-technology-standards/mobile/flutter.md) guide (and the [Dart](../../14-technology-standards/languages/dart.md) guide's rules in an app). Two pages on Flutter 3.50.2 with `material_ui` 1.13.0 and `package:http` 1.6.0: a project list and a form to create a project, with an API client and a deep-link parser. There is no server and no platform project (`android/`, `ios/`) here: the API is the contract used by the web examples, faked in tests, and the tests run with `flutter test`, not on a device.

## What it contains

| File | What it does |
| --- | --- |
| `lib/src/api.dart` | The only code that calls the server, behind the `ProjectsApi` interface: refuses a base address that is not HTTPS; a 10-second deadline; the access token from a `TokenStore` as a Bearer header; responses checked with patterns (`Project.fromJson` returns `null` for a wrong shape or an ID that is not a UUID); failures turned into `network`, `timeout`, `http`, `unauthorized` or `invalidResponse` errors with a message the UI can show; 422 field errors for name and budget only. |
| `lib/src/validation.dart` | The server's validation rules for fast feedback as a `sealed` result, with money in cents and lengths in code points. |
| `lib/src/deep_links.dart` | The only place incoming links are parsed: `Uri.tryParse`, the verified `https://app.example.com` host or the `standardapp` scheme, no user information or port, and a `switch` over the path segments with UUIDs for project IDs. |
| `lib/src/projects_page.dart` | Loading (a labelled progress indicator), error in a live region with Try again, empty, and a list of projects. Each load gets a number, so a late answer from an older load, or any answer after the page is gone, is dropped. |
| `lib/src/new_project_page.dart` | Labelled fields with `errorText`; an error summary that takes focus and is a live region; other failures in a live region; the button disabled and a second tap in the same frame ignored while pending; no result reported after the page is gone. |
| `lib/src/app.dart`, `lib/main.dart` | The `MaterialApp` and navigation; the API address from `--dart-define=API_BASE`, with a comment that such values are public. |

## What the tests check

58 test cases.

| Test file | Checks |
| --- | --- |
| `test/validation_test.dart` (13) | Trimming and cents without floating point; one message per field in the form's words; code points, not UTF-16 units; eight refused budget formats; the budget range; formatting cents. |
| `test/api_test.dart` (7) | HTTPS only; the token as a Bearer header, and none without a token; wrong shapes, bad IDs and non-JSON are errors, not data; 401 as `unauthorized` and other statuses as `http`; the request body and 422 field errors; the created project; network failure and deadline told apart. |
| `test/deep_links_test.dart` (22) | Six accepted links and sixteen rejected ones (other hosts and look-alikes, user information, ports, `http`, other schemes, unknown routes, bad IDs, an encoded slash, over-long links). |
| `test/projects_page_test.dart` (9) | A labelled loading indicator, then the projects; the error in a live region with a retry; a generic message for unexpected errors; the empty state; a late answer from an earlier load ignored; an answer after the page is gone dropped; opening a project and the form; Android and iOS tap-target, labelled tap-target and text-contrast guidelines; no overflow at twice the text size. |
| `test/new_project_page_test.dart` (7) | Local validation, then focus on the summary; the parsed input sent; server field errors in the summary; other failures in a live region and old errors cleared; a second tap in the same frame ignored and the button disabled; no result after the page is gone; the accessibility guidelines. |

## Run it

Flutter 3.50.2 (which includes Dart 3.14.2).

```bash
cd examples/flutter
flutter pub get --enforce-lockfile
dart format --output=none --set-exit-if-changed lib test
flutter analyze --fatal-infos
flutter test
```

## Recorded result

The example was written without a local Flutter SDK and is verified in CI only: the `Flutter example` job clones the `3.50.2` tag of `flutter/flutter`, checks that it is commit `7ba05ddf9b7af365a5d690bd7c42718d74a17a75`, then runs the four steps above on Linux. The lockfile was produced by that job.

Findings from bringing it up in CI:

- `flutter analyze --fatal-infos` failed on every `import 'package:flutter/material.dart'`: Flutter deprecated the framework's Material library (since 3.47) in favour of the `material_ui` package, and Cupertino in favour of `cupertino_ui`. The example now depends on `material_ui` 1.13.0. `containsSemantics` in `flutter_test` is deprecated in favour of `isSemantics`.
- `dart format` in Dart 3.14 split several lines differently from the code as written; the formatted version is committed.

## Limits

- No device, emulator or platform build: platform channels, real screen readers, gestures and release builds are not exercised. Use `integration_test` on devices and manual VoiceOver and TalkBack passes for those.
- No state-management package, router package, secure-storage package or localization.
- Only Flutter 3.50.2 on Linux was run.
