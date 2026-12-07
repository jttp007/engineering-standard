---
id: development.coding
status: draft
owner: Development Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Production coding standard

## Objective

Keep code correct, explicit, maintainable, and safe to change, and keep untrusted data from ever being treated as code, as a path outside its directory, as a destination the service should not reach, or as a value the domain does not allow.

## Scope

All implementation languages. This page holds the rules that apply to any code; language pages under [technology standards](../14-technology-standards/languages/python.md) refine syntax and tooling. Related pages: [type safety](type-safety.md) for modelling and runtime validation, [error handling](error-handling.md) for failures, logging, and safe error responses, [refactoring](refactoring.md) for changing existing code, [API security](../06-security/api-security.md) for API-specific controls, [secrets management](../06-security/secrets-management.md), and [CI and supply chain](../07-devops/ci-and-supply-chain.md) for dependencies.

## Current context (checked 2026-12-07)

- **OWASP Top 10:2025 is the current awareness list.** Its categories include A01 Broken Access Control, A03 Software Supply Chain Failures, A05 Injection, and A10 Mishandling of Exceptional Conditions. It is an awareness document, not a coding standard; the OWASP Cheat Sheet Series and ASVS hold the specific controls.
- **Command injection is also argument injection.** The OWASP OS Command Injection Defense Cheat Sheet puts avoiding OS commands first (use a library or API instead), then structured arguments with allowlist validation of the command and its arguments. It warns that "Every OS Command Injection is also an Argument Injection" and recommends `--` to end option parsing for commands that support it.
- **SSRF defences must check the address actually used.** The OWASP SSRF Prevention Cheat Sheet requires exact, lower-case host comparison "without substring or suffix matching", validation of every resolved A and AAAA address, a connection to those validated addresses while keeping the original host name for TLS and the `Host` header, normalization of IPv4-mapped and NAT64 addresses before checking, and redirects turned off in the HTTP client. Its minimum block list includes cloud metadata addresses (169.254.169.254 and `fd00:ec2::254`), loopback, private, link-local, unique local, and multicast ranges.
- **A file signature is a weak check on its own.** The OWASP File Upload Cheat Sheet says signature validation "should not be used on its own, as bypassing it is pretty common and easy". It recommends an extension allowlist, server-generated names, storage outside the web root, size limits measured after decompression, image re-encoding (which "does not guarantee that all malicious content is removed"), content disarm and reconstruction for documents, and malware scanning where the risk warrants it.
- **Toolchains moved this year.** Python 3.15 was released on 9 October 2026 and TypeScript 7.0, a native port with `strict` on by default, on 8 July 2026; see [type safety](type-safety.md) for what changed in type checking.

## Engineering principles

- **Code is read far more than written.** Names, structure, and comments serve the next reader, who may be an AI agent with no other context.
- **Parse at the edge, trust inside.** Untrusted input is converted once, at the boundary, into values that carry their guarantees; the rest of the code does not re-check or guess.
- **Data stays data.** Values reach SQL, shells, file systems, HTML, and URLs only through APIs that keep them separate from the instructions.
- **Fail closed and loudly.** An invalid configuration stops startup; an unexpected value is rejected, not coerced.
- **Bound everything.** Sizes, counts, lengths, time, memory, concurrency, and retries all have limits.

## Requirements

### Structure and readability

- Follow the repository's formatter, linter, naming, and file layout. Do not add a competing style system, and do not reformat code you are not otherwise changing.
- Name things by domain intent. Put the unit or time zone in the name or the type when it is not obvious (`timeout_seconds`, `price_cents`, `starts_at_utc`).
- Keep functions cohesive and side effects at clear edges. Add an abstraction when it removes real duplication or isolates a likely change, not in anticipation of one.
- Replace magic values with named constants, and ambiguous boolean parameters with keyword-only arguments, enums, or separate functions.
- Comments explain why, constraints, and non-obvious consequences; they do not restate the code. Mark deliberate quirks and suppressions with the reason (`# noqa: S603 - fixed program and argument list, no shell`).
- Avoid mutable shared state and hidden global configuration. Read configuration once at startup into an immutable value and pass it in.

### Untrusted input

- Treat network, file, environment, database, message, and user input as untrusted. Parse each input once, at the boundary, into typed values (see [type safety](type-safety.md)).
- Reject unknown fields, check every required field, and bound the size of every string, number, collection, and nesting level. Match formats against the whole value (`re.fullmatch`, anchored patterns), not a prefix.
- Report all problems with a location (a JSON Pointer for JSON input) and a fixed message. Never echo the submitted value in an error, because it may be a secret or an injection payload.
- Validate configuration at startup and refuse to start on any problem. Name the key, never the value; keep secrets out of `repr`, `toString`, and logs; never default a required secret or a security setting.
- Static types do not validate runtime data, and a lenient conversion is not validation: in Python `int()` accepts `" 80"`, `"+80"`, `"8_0"`, and non-ASCII digits, and `bool("false")` is true.

### Injection and output

- Use parameterized SQL and safe query APIs. Parameters stop injection but not wildcards: escape `%`, `_`, and the escape character when user input goes into `LIKE`, and use an allowlist for identifiers such as sort columns.
- Prefer a library or API to running a program. When a program must run, pass a fixed program and an argument list with no shell, use `--` before user-supplied values for programs that support it, validate arguments against an allowlist, and set a timeout.
- Never evaluate, deserialize into arbitrary types, or template user input as code (`eval`, `pickle`, YAML full loaders, string-built LDAP, XPath, or NoSQL queries).
- Encode output for its final context: HTML text, HTML attribute, URL, JavaScript, CSS, SQL, and shell are different contexts. Use the framework's auto-escaping and never mark user content as safe.

### Files and paths

- Resolve a user-supplied path against its base directory, following symlinks, and check containment by path components, not string prefixes (`/srv/data2` starts with `/srv/data`). Reject NUL bytes, absolute paths, and backslashes. Where other users can write to the directory, open with `openat2` and `RESOLVE_BENEATH` or component by component with `O_NOFOLLOW` to avoid a check-then-use race.
- For uploads, allow only the extensions the feature needs, check the content against the extension, bound the size (after decompression for archives), store under a generated name outside any executable or public path, and take the content type from the allowlist, never from the client. Add re-encoding, content disarm, or malware scanning according to the risk.

### Outbound requests

- Avoid fetching user-supplied URLs. When the destination comes from input, accept only an identifier or path and build the URL from a fixed scheme, host, and port where possible.
- When a URL must be accepted, apply the [API security](../06-security/api-security.md) SSRF policy: `https` only, no credentials, an exact host allowlist, every resolved address public after unwrapping IPv4-mapped and NAT64 addresses, a connection pinned to those addresses with the original host name for TLS, redirects off (or each hop checked the same way with a bound), and time and size limits. Back it with an egress firewall.

### Authorization and business rules

- Enforce authentication, object, property, and function authorization, tenant isolation, and business invariants server-side on every path, including background jobs, exports, alternate HTTP methods, and bulk operations. Keep the check next to the operation it protects.
- Protect invariants under retries and concurrency with transactions, unique constraints, idempotency keys, and version checks. Test abuse cases such as coupon or invitation reuse, quantity and ownership manipulation, races, and replay.

### Errors, logs, and resources

- Handle every error deliberately, following [error handling](error-handling.md): propagate when the caller can act, translate at boundaries, keep the cause, and return stable, safe errors without stack traces, SQL, paths, or credentials.
- Use structured logs with stable event names and correlation identifiers; redact secrets and personal data; log each failure once.
- Release resources with the language's guaranteed-cleanup idiom (`with`, `using`, `defer`, try-with-resources, RAII). Bound threads, tasks, queues, connections, file handles, and memory, and define cancellation and backpressure for concurrent code.

### Dependencies and compatibility

- Justify each new dependency by capability, provenance, maintenance, license, and security posture; do not add one to avoid a small, clear implementation. Remove unused dependencies. Pin and verify them as [CI and supply chain](../07-devops/ci-and-supply-chain.md) requires.
- Keep public and persisted contracts backward compatible unless an approved migration says otherwise.

### Secure platform defaults

- Use secure framework defaults and narrow capabilities. Apply browser protections (CSP, `nosniff`, framing controls, secure cookies, CSRF defences) where browsers are involved, and document TLS termination and proxy assumptions. Do not add HSTS to a local HTTP-only example or to a host before HTTPS works everywhere on it.

## Recommended practices

- Make the secure path the easy one: one shared parser, one `safe_join`, one outbound HTTP client with the SSRF checks built in, so code cannot forget a step.
- Return values from functions and inject dependencies (clock, resolver, random name source) at integration boundaries, so behaviour is testable without network or sleep.
- Prefer immutable values and small interfaces. Keep business rules in one place rather than copied into handlers.
- Let linters with security rules (for Python, Ruff's `S` rules) flag risky calls, and require a written reason on every suppression.

## Implementation examples

The tested [development example](../examples/development/README.md) implements each rule above in Python with the standard library. Path containment checks components after resolving symlinks:

```python
def safe_join(base: Path, user_path: str) -> Path:
    if "\x00" in user_path or "\\" in user_path:
        raise UnsafePathError("path contains a forbidden character")
    relative = PurePosixPath(user_path)
    if relative.is_absolute():
        raise UnsafePathError("absolute paths are not allowed")
    root = base.resolve(strict=True)
    target = (root / relative).resolve()
    if not target.is_relative_to(root):
        raise UnsafePathError("path escapes the base directory")
    return target
```

The outbound check refuses before any DNS lookup unless the URL is `https` to an exactly allowed host on port 443, then refuses if any resolved address is internal after unwrapping IPv4-mapped and NAT64 forms, and returns the addresses to connect to:

```python
for raw in resolve(host):
    address = _embedded_ipv4(ipaddress.ip_address(raw))
    if not address.is_global or address.is_multicast:
        raise BlockedUrlError("destination address is not allowed")
    addresses.append(address)
```

`is_global` alone is not enough: Python reports multicast addresses and `64:ff9b::a9fe:a9fe` (NAT64 for 169.254.169.254) as global, and the tests prove both are blocked. A child process gets the value as one argument, so `x; touch pwned` and `$(touch pwned)` stay literal, while the same value through `shell=True` runs the command in the test that demonstrates the anti-pattern:

```python
subprocess.run(
    [sys.executable, "-I", "-c", _ECHO, value],
    capture_output=True, text=True, timeout=timeout, check=True,
)
```

A prefix search escapes wildcards as well as using a parameter, so a search for `%` returns nothing instead of every row:

```python
def escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

conn.execute(
    "SELECT email FROM users WHERE email LIKE ? ESCAPE '\\' ORDER BY email LIMIT ?",
    (escape_like(prefix) + "%", limit),
)
```

Configuration fails closed and names keys, never values: `PORT=٨٠٨٠` (Arabic-Indic digits, which `int()` accepts) and `DEBUG=False` are rejected, and the database URL is excluded from `repr`. The example's 224 tests, Ruff with security rules, and strict mypy run in CI, and 82 deliberate bugs, such as a string-prefix containment check, suffix host matching, or `is_private` instead of `is_global`, each made a test fail.

## Anti-patterns

- Magic values, ambiguous booleans, copied business rules, speculative generic frameworks, excessive inheritance, and dead code kept "for later".
- Broad exception swallowing, unchecked casts, and suppressions without a reason.
- Building SQL, shell commands, HTML, or URLs by string concatenation with user input; `shell=True` with any variable part.
- Checking path containment with `startswith`, or not following symlinks before checking.
- Trusting the client's filename, extension, or `Content-Type`; serving uploads from an executable or public path.
- Host allowlists matched by suffix or substring; checking a URL's host and then letting the HTTP client resolve it again or follow redirects.
- `int()`, `bool()`, or `float()` used as validation; defaults for required secrets; errors that echo submitted values.
- Unbounded resource creation: threads, queues, buffers, retries, or result sets without a limit.

## Security considerations

Most rules on this page are security rules, because most vulnerabilities start as ordinary code that trusts its input. Checks only protect what they cover: an allowlist check on a URL does nothing if a second code path fetches URLs directly, so route every fetch, file access, and command through the shared, tested function. Application checks can be bypassed by bugs, so keep network egress controls, least-privilege file permissions, and sandboxing as independent layers.

## Performance considerations

Validation is cheap compared with the I/O around it; bound input sizes so that it stays cheap under attack. Compile regular expressions once and keep them linear (no nested quantifiers on user input). Resolve DNS once per request and reuse the validated addresses. Measure representative workloads before optimizing, and keep the optimized code behind the same tests.

## Testing requirements

- Tests for each boundary: valid input, every invalid field, unknown fields, exact bounds on both sides, wrong types (including booleans and floats for integers), and oversize input.
- Hostile-input tests for every sink: SQL injection and wildcard strings, shell metacharacters, path traversal through `..`, absolute paths, symlinks and sibling directories, upload type confusion, and SSRF through internal addresses, IPv4-mapped and NAT64 forms, redirects, look-alike hosts, and credentials in URLs.
- A test that errors and logs never contain the submitted secret or value.
- Mutation testing, or at least a manual check that the security tests fail when the check is removed, for validation and authorization code.

## AI agent instructions

Discover local conventions before changing them, and keep diffs focused on the task. Before writing code that touches a sink (SQL, shell, file system, outbound HTTP, HTML), find the project's shared safe function and use it; if there is none, add one with tests rather than inlining a one-off check. Never introduce `shell=True`, `eval`, unsafe deserialization, or string-built queries with variable input. Do not add a dependency merely to avoid a small, clear implementation. Report which hostile inputs you tested and which sinks remain untested.

## Verification checklist

- [ ] Formatter, linter (with security rules), type checker, and tests pass as configured by the repository.
- [ ] Each untrusted input is parsed once at the boundary: unknown fields rejected, whole-value formats, bounded sizes, errors without echoed values.
- [ ] Configuration is validated at startup, fails closed, and keeps secrets out of `repr` and logs.
- [ ] SQL is parameterized, `LIKE` wildcards are escaped, and identifiers are allowlisted.
- [ ] No shell; programs get argument lists, `--` where supported, a timeout, and allowlisted arguments.
- [ ] Paths are resolved and checked by component; uploads are allowlisted, content-checked, bounded, renamed, and stored outside public paths.
- [ ] Outbound requests use exact host allowlists, public-address checks after unwrapping, pinned addresses, no unchecked redirects, and egress controls.
- [ ] Authorization and invariants are enforced server-side on every path, including jobs and bulk operations.
- [ ] Errors follow [error handling](error-handling.md); resources and concurrency are bounded.
- [ ] New dependencies are justified and pinned; public contracts are compatible or migrated.

## References

- [Development examples](../examples/development/README.md): the tested implementation of this page's rules.
- [OWASP Top 10:2025](https://top10.owasp.org/2025/) (awareness taxonomy, not a complete coding standard; checked 2026-12-07)
- [OWASP OS Command Injection Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html) (checked 2026-12-07)
- [OWASP Server-Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) (checked 2026-12-07)
- [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) (checked 2026-12-07)
- [OWASP Input Validation](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html), [Cross-Site Scripting Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html), and [Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Injection_Prevention_Cheat_Sheet.html) Cheat Sheets (reviewed 2026-12-05)
- [Python `ipaddress` module](https://docs.python.org/3/library/ipaddress.html) (`is_global`, `ipv4_mapped`; behaviour checked on Python 3.12.3 and 3.14.6)
- [Type safety](type-safety.md), [error handling](error-handling.md), [refactoring](refactoring.md), [security baseline](../06-security/security-baseline.md), and [API security](../06-security/api-security.md)

## Last reviewed

2026-12-07. OWASP sources checked on that date; the Python examples were run on Python 3.14.6 and 3.12.3. Review again when the OWASP Top 10 or the cited cheat sheets change, or when a supported language changes its process, path, or address APIs.
