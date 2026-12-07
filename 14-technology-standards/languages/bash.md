---
id: technology.language.bash
status: draft
owner: Platform Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Bash

## Version context

- The latest GNU Bash release listed on ftp.gnu.org on 2026-12-07 is **5.3** (2025-07-30); 5.2.37 is the last 5.2 patch release listed. Distributions ship different versions (many Linux systems have 5.1 or 5.2; macOS ships 3.2 for licensing reasons).
- Declare the minimum Bash version and operating systems in the script header and README. If you need only POSIX features, write a POSIX `sh` script and test it with `dash`; if you need arrays, `[[ ]]`, or `local`, require Bash and say which version (the example needs 4.4 or newer and was tested on 5.2.21).
- Use Bash for orchestration and glue. For parsing, data structures, complex logic, or long-lived services, use Python, Go, or another language ([language selection](../../02-development/coding-standard.md)).
- Tested versions: Bash 5.2.21, ShellCheck 0.11.0 (see [language examples](../../examples/languages/README.md)).

## Recommended architecture and structure

- Keep scripts short, single-purpose, and safe to run from any working directory. Put the entry logic in `main` and call it at the end (`main "$@"`) so functions are defined before use and the file can be sourced for testing.
- Separate pure helper functions from commands that change the system, and make destructive actions explicit (a confirmation flag or a dry-run mode).
- Document usage, exit codes, required commands, and environment variables in the header. Return distinct exit codes for usage errors, refusals, and failures, as the example does (2, 3, 4).

## Conventions

- Start with `#!/usr/bin/env bash` (or the exact path your platform guarantees) and `set -Eeuo pipefail`. Know the limits: `set -e` is ignored in conditions, `&&`/`||` lists, and some subshells, and `pipefail` only reports a failure; test failure behavior rather than assuming the options catch everything.
- **Quote every expansion** (`"$var"`, `"${arr[@]}"`, `"$(cmd)"`), use arrays for argument lists, and use `--` before user-supplied operands so a file named `-rf` is not an option. Set `IFS=$'\n\t'` to reduce accidental word splitting, but still quote.
- Use `[[ ]]` for tests in Bash, `$(...)` for substitution, `local` for function variables, `readonly` for constants, and `printf` rather than `echo` for data.
- Never parse `ls` or human-oriented command output; use globs, `find -print0` with `read -d ''`/`xargs -0`, or machine-readable flags. Check each command's exit status.
- Run ShellCheck on every script (`shellcheck -x`) and fail CI on findings; format consistently (`shfmt`).
- Use `mktemp` for temporary files, create them next to the destination if you will rename them, and remove them in an `EXIT` trap. Trap `INT` and `TERM` and exit with `130`/`143` so the `EXIT` trap runs.

## Dependencies and security

- Treat environment variables, arguments, file names, and command output as untrusted. Avoid `eval` and building commands in strings. Never run `curl | sh`.
- Set a known `PATH` (or use absolute paths) in privileged scripts; validate that targets are inside the expected directory before deleting or overwriting; avoid following symlinks you did not expect. Use `rm -rf` only on variables that are checked to be non-empty (`${var:?}`).
- Do not print secrets. Disable `xtrace` (`set +x`) around sensitive commands, never pass secrets as arguments (they appear in the process list), and prefer files with strict permissions or standard input.
- Declare and check external commands and their versions (`command -v tar`); pin versions of downloaded tools and verify checksums or signatures.
- Avoid running as root; use `umask` and explicit file modes when creating files.

## Testing and operations

- Combine **ShellCheck** (static) with executable tests of failure and quoting cases. Use Bats or a small harness (the example runs each test in a temporary directory). Test file names with spaces, leading dashes, and newlines; missing arguments; existing destinations; failed subcommands; interruption by `SIGTERM`; and running from a different working directory.
- Static analysis does not replace tests: in the example, removing the quotes around `$tmp` passed every runtime test because `IFS` excluded spaces, yet ShellCheck flagged it (SC2086); removing the `EXIT` trap passed ShellCheck but failed the interruption test. Run both.
- Add timeouts (`timeout 30 cmd`), bounded retries, meaningful exit codes, and logging to standard error. Make cleanup idempotent.
- Test on every platform and Bash version you declare.

## Performance considerations

- Process creation dominates shell cost. Avoid spawning `grep`/`sed`/`awk` per line in a loop; use built-in parameter expansion, `read`, or one process over the whole stream.
- Stream large inputs rather than loading them into variables; `$(...)` strips trailing newlines and cannot hold NUL bytes.
- Measure before replacing a clear script with a more complex program; rewrite when the logic outgrows the shell.

## Deployment and anti-patterns

- Install with an explicit owner, mode (`0755`), shebang, and documented prerequisites. Package scripts with the application rather than downloading them at run time. Run in CI with `shellcheck` and the tests.
- Anti-patterns: unquoted variables; `for f in $(ls)`; `eval`; `cd` without checking success; `rm -rf "$dir/"` with an unset `dir`; silent pipelines whose first stage fails; parsing JSON with `grep` (use `jq`); scripts that require root by default; hidden network downloads.

## Production readiness

- [ ] Shell, minimum version, platform, and external commands are declared and checked.
- [ ] ShellCheck passes; tests cover quoting, failure paths, interruption, and cleanup.
- [ ] Targets and inputs are validated before destructive actions; operations are atomic where possible.
- [ ] Secrets are absent from arguments, output, and traces.
- [ ] Exit codes and logging are documented and consistent.

## Implementation example

```bash
set -Eeuo pipefail
IFS=$'\n\t'

tmp=""
cleanup() { [[ -n "$tmp" && -e "$tmp" ]] && rm -f -- "$tmp"; return 0; }
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

[[ ! -e "$dest" && ! -L "$dest" ]] || die 3 "destination already exists: $dest"
tmp="$(mktemp -- "$dest_dir/.archive.XXXXXX")"
tar -czf "$tmp" -C "$src" -- . || die 4 "tar failed"
mv -n -- "$tmp" "$dest"   # atomic rename on the same filesystem
tmp=""
```

The complete script and its 8 tests are in [`examples/languages/bash`](../../examples/languages/README.md): ShellCheck is clean and all tests pass (awkward file names, refusal to overwrite, bad arguments, symlinked source, option-like names, failed archive leaving nothing behind, any working directory, `SIGTERM` cleanup).

## References

- [GNU Bash manual](https://www.gnu.org/software/bash/manual/bash.html); checked 2026-12-07.
- [GNU Bash release directory](https://ftp.gnu.org/gnu/bash/).
- [ShellCheck wiki](https://www.shellcheck.net/wiki/).
- [Google Shell Style Guide](https://google.github.io/styleguide/shellguide.html).
- [Bats: Bash Automated Testing System](https://bats-core.readthedocs.io/).
- [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html).
- PyPI data for `shellcheck-py` (0.11.0.1, bundling ShellCheck 0.11.0), read 2026-12-07.
- Executable evidence: [language examples](../../examples/languages/README.md).

## Last reviewed

2026-12-07
