# Language examples

Executable evidence for the language guides: [TypeScript](../../14-technology-standards/languages/typescript.md), [JavaScript](../../14-technology-standards/languages/javascript.md), [Python](../../14-technology-standards/languages/python.md), [Bash](../../14-technology-standards/languages/bash.md), [Go](../../14-technology-standards/languages/go.md), [Rust](../../14-technology-standards/languages/rust.md), [Java](../../14-technology-standards/languages/java.md), [PHP](../../14-technology-standards/languages/php.md), [C#](../../14-technology-standards/languages/csharp.md), [Dart](../../14-technology-standards/languages/dart.md), and [SQL](../../14-technology-standards/languages/sql.md).

## Shared test vectors

`vectors/create-user.json` holds 28 cases for one small rule set: parse an untrusted "create user" payload into a typed value or a fixed-order list of field errors. Nine languages (TypeScript, JavaScript, Python, Go, Rust, Java, C#, PHP, and Dart) implement the rules and run the same file, so the implementations cannot drift apart.

The rules:

- The input must be an object, otherwise one error on `$` (`not_object`).
- `email` is required. A missing key gives `required`; any non-string, including `null`, gives `invalid_email`. After trimming Unicode whitespace it must be 3 to 254 code points, contain exactly one `@` that is neither first nor last, contain no whitespace or control characters, have a `.` in the domain, and not end with `.`.
- `role` is optional and defaults to `member`. It must be the string `member` or `viewer`; `admin`, `null`, and other types give `invalid_role`.
- `displayName` is optional (missing gives `null`). A non-string or `null` gives `invalid_type`; after trimming, an empty value gives `required`, a control character gives `invalid_characters`, and more than 80 code points gives `too_long`.
- Unknown fields are rejected, sorted by name, as `unknown_field` (including a `__proto__` key).
- Errors come in a fixed order: email, role, displayName, then unknown fields.

Vectors added during this work found real bugs: three "`null` is not missing" vectors failed the Python parser, which used `dict.get` and treated `null` like an absent key; two no-break-space (U+00A0) vectors failed the Java parser, because `String.strip()` and `Character.isWhitespace` do not treat U+00A0 as whitespace.

## What each folder shows

| Folder | Checks | Tests |
| --- | --- | --- |
| `typescript` | `tsc --noEmit` with `strict`, `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`, and `erasableSyntaxOnly`; shared vectors; a bounded `fetchJson` (deadline, size limit, status). | 33 (`node --test`, types stripped by Node) |
| `javascript` | ESLint 10 flat config; JSDoc type check through `tsc`; shared vectors; an unsafe recursive merge that really pollutes `Object.prototype` and a safe merge that does not. | 30 |
| `python` | `ruff format`, `ruff check` (rules E, F, I, B, UP, S, SIM, C4, PT, RUF, ASYNC), `mypy --strict`; shared vectors; `bool` is not an `int` quantity; `Decimal` money; subprocess without a shell and with a timeout. | 45 (pytest) |
| `bash` | ShellCheck; an atomic archive script with a test harness: awkward file names, no overwrite, bad arguments, symlink source, option-like names, failed archive cleanup, any working directory, `SIGTERM` cleanup. | 8 |
| `go` | `gofmt`, `go vet`, `go test -race`; shared vectors as subtests; `FetchJSON` with a deadline, a size limit, no redirects, and no overflow at the largest limit; an endless body that counts bytes served. | 8 test functions plus 28 vector subtests |
| `rust` | `cargo fmt --check`, `cargo clippy -D warnings` with `unwrap_used`, `expect_used`, `panic`, and `indexing_slicing` denied and `unsafe_code` forbidden; shared vectors; `read_limited` with `Read::take`, tested with a counting endless reader. | 4 (one runs all vectors) |
| `java` | `javac -Xlint:all -Werror` (release 25); JUnit 6 parameterized vectors; sealed `Result` records; code points versus UTF-16 units; `strip()` missing U+00A0; `readAtMost` with `readNBytes`. Jackson is test-only. | 34 |
| `php` | PHPStan level `max` on `src` and `tests`; PHPUnit 12 strict mode; shared vectors decoded as objects; associative decoding cannot tell `{}` from `[]`; `mb_strlen` versus `strlen`; `trim()` missing U+00A0. | 31 |
| `csharp` | .NET 10 with nullable, warnings as errors, `latest-recommended` analyzers, and code style in build; xUnit v3 on Microsoft.Testing.Platform; shared vectors; `ReadAtMostAsync` with an endless stream, cancellation, and no overflow at `int.MaxValue`. | 34 |
| `dart` | `dart format`, `dart analyze --fatal-infos` with `strict-casts`, `strict-inference`, `strict-raw-types` and extra lints (`unawaited_futures`, `cancel_subscriptions`, and others); shared vectors with a `sealed` result and an exhaustive `switch`; `containsKey` to tell a missing key from `null`; runes versus UTF-16 units; `readAtMost` on a `Stream` that cancels the subscription at the limit or the deadline. | 39 (`dart test`: 28 vectors, 4 more parser tests, 7 for `readAtMost`) |
| `sql` | SQLite `STRICT` schema with `CHECK`, `UNIQUE`, and foreign keys; named queries all parsed in a test; injection, `NULL` and `NOT IN`, `LEFT JOIN` counts, integer division, keyset pagination, upsert, window function, index use, foreign-key `PRAGMA` behavior; Ruff and `mypy --strict` on the tests. | 15 (pytest) |

## Run it

Node.js 22.18 or newer, Python 3.12 or newer, Bash 4.4 or newer, Go 1.26 or newer, Rust 1.90 or newer, JDK 25 with Maven 3.9, PHP 8.3 or newer with Composer, the .NET 10 SDK, and the Dart 3.14 SDK.

```bash
cd examples/languages/typescript && npm ci && npm run check
cd ../javascript && npm ci && npm run check

cd ../python && python -m venv .venv && . .venv/bin/activate
pip install -r requirements.lock
pytest && ruff format --check . && ruff check . && mypy
cd ../sql && pytest && ruff format --check . && ruff check . && mypy   # same tools as the Python example

cd ../bash && pip install shellcheck-py==0.11.0.1   # or install ShellCheck from your package manager
shellcheck -x scripts/*.sh tests/*.sh && bash tests/run_tests.sh

cd ../go && test -z "$(gofmt -l .)" && go vet ./... && go test -race ./...
cd ../rust && cargo fmt --check && cargo clippy --locked --all-targets -- -D warnings && cargo test --locked
cd ../java && mvn -B verify
cd ../php && composer install && composer check
cd ../csharp && dotnet test --solution LangDemo.slnx
cd ../dart && dart pub get --enforce-lockfile && dart format --output=none --set-exit-if-changed . && dart analyze --fatal-infos && dart test
```

## Recorded result

On 2026-12-07 on Linux:

- Node.js 22.23.5: TypeScript 7.0.2 (33 passed, type check clean) and JavaScript (30 passed, ESLint 10.16.0 and type check clean).
- Python 3.13.18 with pytest 9.2.0, Ruff 0.17.6, and mypy 2.4.1: Python (45 passed) and SQL with SQLite 3.53.1 (15 passed), both lint and type clean.
- Bash 5.2.21: 8 passed, ShellCheck 0.11.0 clean.
- Go 1.26.0 and 1.27.4: all tests pass with `-race`; `gofmt` and `go vet` clean.
- Rust 1.100.1: 4 passed; `fmt` and `clippy -D warnings` clean. Rust 1.90.0 (the declared minimum): 4 passed.
- Oracle JDK 25.0.5.1 with Maven 3.9.11: 34 passed with `-Xlint:all -Werror`.
- PHP 8.3.6: 31 passed (PHPUnit 12.5.47); PHPStan 2.4.0 level `max` reports no errors.
- .NET SDK 10.0.115 (runtime 10.0.15): 34 passed; `dotnet list package --vulnerable` reports none.

Dart was added on 2026-12-09 and runs in CI only (Dart 3.14.3 on Linux; no local Dart SDK was used): the `Dart example` job passed format, analysis and all 39 tests at commit 824a44b. Its first CI run failed only on formatting, because Dart 3.14's formatter splits some lines differently from the code as written; the formatted code and the lockfile produced by CI are committed.

Mutations tried, each of which failed as intended:

- Counting UTF-16 units or bytes instead of code points (a shared vector failed in TypeScript, Go, Rust, Java, C#, and PHP).
- Allowing an `admin` role in TypeScript (the compiler rejected it); removing the prototype-key guard in JavaScript (a test failed); a `var`/`==` file (ESLint failed).
- Removing the `bool` check and enabling `shell=True` in Python (tests failed, and Ruff flagged S602); the original Python `dict.get` handling of `null` (the new vectors failed).
- Removing the `EXIT` trap in Bash (the interruption test failed). Removing quotes in Bash was flagged by ShellCheck (SC2086), but the runtime tests still passed because `IFS` excluded spaces.
- Go: removing `io.LimitReader` (only the endless-body test caught it; a finite oversized body was read in full and still rejected), following redirects, and `maxBytes+1` overflowing at `math.MaxInt64` (a test failed).
- Rust: removing `take()` (the counting reader saw 1 GiB served; `std::io::repeat` hid this mutation because its `read_to_end` is special-cased) and indexing a slice (Clippy denied it).
- Java: replacing `readNBytes` with `readAllBytes` (out of memory on the endless stream) and using `String.strip()` (two vectors failed).
- PHP: accepting arrays as objects (tests failed and PHPStan reported it).
- C#: removing the size check (the endless-stream test failed) and `max + 1` overflowing at `int.MaxValue` (a test failed with `OverflowException`).
- SQL: removing the date `CHECK` (the constraint test failed).

## Limits

- Only the versions above were run locally. CI runs each example on one version per language (PHP on 8.3 and 8.6). Python 3.14 and 3.15, Node.js 24 and 26, Bash 5.3, PHP 8.4 and 8.5, and .NET 11 were not tested.
- The examples are small demonstrations of the guides' rules, not frameworks or application templates. Email validation here is intentionally simple and is not a full RFC 5322 parser; confirm ownership of an address by sending a message to it.
- "Whitespace" means the Unicode White_Space property as each platform approximates it; the vectors cover ASCII space and U+00A0, not every code point.
- Windows and macOS were not tested; the Bash example assumes a Unix-like system with `tar` and `mktemp`.
