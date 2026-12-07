# Language examples

Executable evidence for the language guides: [TypeScript](../../14-technology-standards/languages/typescript.md), [JavaScript](../../14-technology-standards/languages/javascript.md), [Python](../../14-technology-standards/languages/python.md), and [Bash](../../14-technology-standards/languages/bash.md). Guides for other languages will add their own folders here.

## Shared test vectors

`vectors/create-user.json` holds 23 cases for one small rule set: parse an untrusted "create user" payload into a typed value or a fixed-order list of field errors. TypeScript, JavaScript, and Python each implement the rules and run the same vectors, so the three cannot drift apart. The vectors cover non-object input, missing and malformed email, unknown fields (including a `__proto__` key), a forbidden `admin` role, control characters, and display-name length counted in code points (80 emoji pass, 81 fail), which is a case where `string.length` in JavaScript would have disagreed.

## What each folder shows

| Folder | Checks | Tests |
| --- | --- | --- |
| `typescript` | `tsc --noEmit` with `strict`, `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`, and `erasableSyntaxOnly`; shared vectors; a bounded `fetchJson` (deadline, size limit, status). | 28 (`node --test`, types stripped by Node) |
| `javascript` | ESLint 10 flat config; JSDoc type check through `tsc`; shared vectors; an unsafe recursive merge that really pollutes `Object.prototype` and a safe merge that does not. | 25 |
| `python` | `ruff format`, `ruff check` (rules E, F, I, B, UP, S, SIM, C4, PT, RUF, ASYNC), `mypy --strict`; shared vectors; `bool` is not an `int` quantity; `Decimal` money; subprocess without a shell and with a timeout. | 40 (pytest) |
| `bash` | ShellCheck; an atomic archive script with a test harness: awkward file names, no overwrite, bad arguments, symlink source, option-like names, failed archive cleanup, any working directory, `SIGTERM` cleanup. | 8 |

## Run it

Node.js 22.18 or newer, Python 3.12 or newer, and Bash 4.4 or newer.

```bash
cd examples/languages/typescript && npm ci && npm run check
cd ../javascript && npm ci && npm run check

cd ../python && python -m venv .venv && . .venv/bin/activate
pip install -r requirements.lock
pytest && ruff format --check . && ruff check . && mypy

cd ../bash && pip install shellcheck-py==0.11.0.1   # or install ShellCheck from your package manager
shellcheck -x scripts/*.sh tests/*.sh && bash tests/run_tests.sh
```

## Recorded result

On 2026-12-07 on Linux with Node.js 22.23.5, Python 3.13.18, and Bash 5.2.21: TypeScript 7.0.2 (28 passed, type check clean), JavaScript (25 passed, ESLint 10.16.0 and type check clean), Python (40 passed, Ruff 0.17.6 and mypy 2.4.1 clean), Bash (8 passed, ShellCheck 0.11.0 clean).

Mutations tried, each of which failed as intended: counting UTF-16 units instead of code points (a shared vector failed); allowing an `admin` role in TypeScript (the compiler rejected it); removing the prototype-key guard (a test failed); a `var`/`==` file (ESLint failed); removing the `bool` check and enabling `shell=True` in Python (tests failed, and Ruff flagged S602); removing the `EXIT` trap in Bash (the interruption test failed); removing quotes in Bash (ShellCheck flagged SC2086, but the runtime tests still passed because `IFS` excluded spaces).

## Limits

- Only the tested interpreter versions above were run. Python 3.14 and 3.15, Node.js 24 and 26, and Bash 5.3 were not available in the test environment.
- The examples are small demonstrations of the guides' rules, not frameworks or application templates. Email validation here is intentionally simple and is not a full RFC 5322 parser; confirm ownership of an address by sending a message to it.
- Windows and macOS were not tested; the Bash example assumes a Unix-like system with `tar` and `mktemp`.
