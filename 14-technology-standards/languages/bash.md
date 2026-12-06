---
id: technology.language.bash
status: draft
owner: Platform Engineering
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Bash

## Version context

Declare the required Bash version and operating system. Prefer POSIX shell when the script only needs portable POSIX features; do not assume Bash exists on every system.

## Recommended architecture and structure

Use Bash for orchestration and glue, not complex business logic, parsers, or long-lived services. Keep scripts short, single-purpose, and safe to run from arbitrary working directories. Separate reusable functions only when callers need them.

## Conventions

Quote expansions, use arrays for argument lists, check command outcomes, and use explicit paths. Enable shellcheck and format consistently. Strict-mode options are useful but have edge cases; test behavior rather than assuming set -e catches every failure.

## Implementation example

Use positional parameters so spaces and metacharacters in a path remain one argument.

    set -- --input "$input_path" --mode safe
    ./processor "$@"

## Dependencies and security

Treat environment variables, filenames, and command output as untrusted. Avoid eval and unsafe word splitting. Pin or check external commands and versions. Do not print secrets under shell tracing; disable xtrace around sensitive operations.

## Testing and operations

Use shellcheck plus a shell test harness for failure and quoting cases. Test under the declared shell and platform. Add timeouts, traps, cleanup, and meaningful exit codes. Do not run unbounded recursive changes without checking target paths.

## Performance considerations

Keep process creation and repeated filesystem scans proportional to the task. Stream large inputs instead of loading them all into shell variables. Measure the actual bottleneck before replacing a clear shell script with a more complex implementation.

## Deployment and anti-patterns

Install with explicit permissions, interpreter shebang, and documented prerequisites. Avoid hidden network downloads, silent pipelines, fragile parsing of human CLI output, and scripts that require administrator privileges by default.

## Production readiness

- [ ] Shell/runtime and external commands are declared
- [ ] Inputs, quoting, paths, and exit codes are safe
- [ ] Cleanup and partial failure are tested
- [ ] Secrets are excluded from tracing and output

## References

- GNU Bash manual: https://www.gnu.org/software/bash/manual/bash.html
- ShellCheck: https://www.shellcheck.net/wiki/
- Google Shell Style Guide: https://google.github.io/styleguide/shellguide.html

## Last reviewed

2026-12-05
