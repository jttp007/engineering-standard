---
id: development.error-handling
status: draft
owner: Development Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Error handling

## Objective

Make failures safe, visible, and recoverable: clients get a stable, useful error without internal details; operators get one complete log record with the cause; security decisions fail closed; and no operation reports success when it failed, was cancelled, or only partly happened.

## Scope

Covers classifying failures, error types and codes, error contracts for HTTP APIs (RFC 9457 problem details), where to catch and translate errors, logging and redaction, failing closed, partial work and atomicity, retries, timeouts and cancellation, cleanup, and language idioms. Related pages: [API design](../04-backend/api-design.md) for API compatibility, [observability](../04-backend/observability.md) for logging and metrics, [timeouts, retries, and load balancing](../09-networking/timeouts-retries-and-load-balancing.md) for retry mechanics, [transactions and concurrency](../05-databases/transactions-and-concurrency.md) for database atomicity, [background processing](../04-backend/background-processing.md) for job failures, and [forms and UI states](../03-frontend/forms-and-ui-states.md) for showing errors to users.

## Current context (checked 2026-12-07)

- **Mishandled errors are now an OWASP Top 10 category.** The OWASP Top 10:2025 adds A10, "Mishandling of Exceptional Conditions", with 24 mapped CWEs, including CWE-209 (error messages containing sensitive information), CWE-636 (not failing securely, "failing open"), CWE-755 (improper handling of exceptional conditions), and CWE-390 (detecting an error without acting on it). Its prevention advice: catch errors where they occur, keep a global handler as a backstop, fail closed and roll back every part of a failed transaction, put limits on everything, handle errors in one consistent way, and monitor repeated errors.
- **RFC 9457 is the HTTP error format.** Problem Details for HTTP APIs (July 2023, obsoleting RFC 7807) defines `type`, `title`, `status`, `detail`, and `instance` members, the `application/problem+json` media type, and extension members that clients must ignore if unknown; it suggests an extension array with JSON Pointers for validation errors and warns that "problem details are not a debugging tool".
- **Stable machine-readable codes.** Google's API guidance (AIP-193) makes a reason code and domain the stable contract for an error, puts request-specific values in metadata so clients never parse message text, and requires messages that do not assume knowledge of the implementation.
- **Language runtimes treat cancellation as special.** In Python, `asyncio.CancelledError` has been a `BaseException` (not an `Exception`) since 3.8 and must almost always be re-raised; `asyncio.TaskGroup` cancels sibling tasks on failure and raises the failures together in an `ExceptionGroup`; and since 3.14 (PEP 765) the compiler warns about `return`, `break`, or `continue` leaving a `finally` block, which silently discards an exception. The Python documentation is at 3.15.2.
- **Wrapping is part of the API.** Go's errors package (`%w`, `errors.Is`, `errors.As`) and JavaScript's `Error` `cause` option (widely available since September 2021) keep the cause chain; the Go team's guidance is to wrap an error to expose it to callers and not to wrap when that would expose implementation details, because a wrapped error becomes part of your API.

## Engineering principles

- **Expected outcomes are part of the design.** Invalid input, missing records, conflicts, and dependency outages are normal; each has a defined type, code, and response.
- **Defects are not handled; they are contained.** An unexpected error is caught only at a boundary, logged with everything needed to fix it, and answered with a generic response.
- **Never lie about the outcome.** Failure, timeout, cancellation, partial success, and unknown outcome are reported as what they are, never as success.
- **Fail closed.** When a security decision cannot be made, the answer is no.
- **One place, one way.** Translation to responses and logging happen at the boundary, the same way everywhere.

## Requirements

1. **Classify failures.** Distinguish invalid input, authentication and authorization failures, missing resources, conflicts with current state, rate limits, transient dependency failures, exceeded deadlines and cancellation, and defects (unexpected errors). Each class has a defined status or result, a retry rule, and a log level.
2. **Typed errors for expected outcomes.** Represent expected outcomes with error types (or result values) that carry a stable machine-readable code, a safe message for the caller, and structured fields for request-specific values. Follow the language's convention (exceptions, result types, or error values) consistently within a codebase.
3. **Stable error contracts.** Codes are documented, never reused for a different meaning, and treated as part of the API: removing a code or changing its meaning is a breaking change. Clients branch on codes and fields, never on message text.
4. **Problem details over HTTP.** HTTP APIs return RFC 9457 problem details with `application/problem+json`: a `type` URI per code (or `about:blank` with the status phrase as `title` when the status says everything), a fixed `title`, the `status`, a `detail` that helps the client fix the problem, the request identifier, and extensions such as a code and per-field errors with JSON Pointers. Use 4xx only for problems the client can fix and 5xx for server failures; send `WWW-Authenticate` with 401 and `Retry-After` with 429 and 503 when a retry time is known. Error responses are not cached (`Cache-Control: no-store`). The framework's own errors (unknown routes, unparseable bodies, size limits, method not allowed) use the same format.
5. **No leaks in responses.** Responses never contain stack traces, exception types or messages from defects, SQL, file paths, internal host names, library versions, secrets, tokens, or other users' data. Where the existence of a resource is sensitive, "not found" and "not yours" return the same response.
6. **Keep the cause.** When adding context or translating an error, keep the original as the cause (`raise ... from`, `%w`, `{ cause }`, exception chaining). Do not expose a lower layer's error types to callers unless they are deliberately part of your API.
7. **Catch where you can act.** Catch an error only to recover, retry, add context, or translate it. Broad catches (`Exception`, `Throwable`, `catch (e)`, `recover()`) are allowed only at boundaries: request handlers, job runners, message consumers, and the top of each thread or task. Empty catch blocks and catch-and-continue without a recorded decision are not allowed.
8. **One boundary handler.** Each entry point (HTTP, gRPC, CLI, job, consumer) has a single global handler that translates typed errors, turns anything else into a generic failure with a request identifier, and logs. It is configured in the framework, not repeated in every handler.
9. **Log once, completely, safely.** Log each failure once, at the boundary: expected client errors at info or warning without a traceback, server-side failures with the code, and defects at error level with the full cause chain and request identifier. Inner layers add context to the error instead of logging it. Redact secrets and personal data from messages and tracebacks, and summarize floods of identical errors instead of logging each one (see [observability](../04-backend/observability.md)).
10. **Fail closed.** Authentication, authorization, signature and token verification, input validation, and payment or limit checks deny when they fail or cannot be completed. Only an explicit "allowed" allows; a timeout, an exception, or an unexpected value is a denial or a retryable 503, never success.
11. **No half-finished state.** A multi-step change either completes or leaves no trace: use one database transaction, or, across systems, idempotent steps with compensation (see [distributed systems](../01-architecture/distributed-systems.md)). Batch operations report each item's outcome and an overall result of complete, partial, or failed. When the outcome of a call is unknown (a timeout after sending), report it as unknown and reconcile; never assume it failed or succeeded.
12. **Retry only what is transient.** Retry only errors declared retryable (dependency unavailable, rate limited, specific transport failures), only for idempotent operations or with an idempotency key, with bounded attempts, backoff with jitter, and the remaining deadline. Defects and client errors are never retried. Mechanics are in [timeouts, retries, and load balancing](../09-networking/timeouts-retries-and-load-balancing.md).
13. **Deadlines and cancellation propagate.** Every operation runs under a deadline passed down to its dependencies. Cancellation is never swallowed: re-raise `CancelledError`, check and return `ctx.Err()`, restore the interrupt flag after `InterruptedException`, and let `OperationCanceledException` propagate. A request that exceeded its own deadline is reported as such (for example 504); a raw timeout from inside a dependency adapter is translated by that adapter into a typed error.
14. **Release resources on every path.** Use the language's scoped cleanup (`with`, `try`-with-resources, `using`, `defer`, RAII) and `finally` blocks that never `return`, `break`, or `continue`. Cleanup failures are logged without hiding the original error.
15. **Stop on broken invariants.** When a check shows that state may be corrupt, stop the operation (and, for a worker, the process, letting its supervisor restart it) instead of continuing; assertions that guard invariants stay enabled in production where the language allows it.
16. **Errors users can act on.** User-facing messages say what happened and what the user can do, keep what the user entered, and show a support reference (the request identifier) for unexpected failures; see [forms and UI states](../03-frontend/forms-and-ui-states.md).

## Recommended practices

- Keep the catalog of error codes next to the API description, with the status, meaning, retry rule, and an example for each.
- Generate client error types from the API description so clients branch on codes.
- Add the request identifier to every response, success or failure, so support can find the log record.
- Alert on the rate of defects (5xx and unexpected errors) per endpoint, not on individual errors.
- Make unhandled-rejection and uncaught-exception handlers log and exit; a process in an unknown state is restarted rather than kept running.
- Review every `catch` and `except` in code review: what does it do with the error, and who will know it happened?

## Implementation examples

The tested [error-handling example](../examples/error-handling/README.md) implements the boundary, redaction, fail-closed checks, batches, and transactional transfers. A validation failure returns:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://errors.example.com/problems/validation-failed",
  "title": "The request has invalid fields",
  "status": 422,
  "detail": "One or more fields are invalid.",
  "instance": "/orders/42",
  "code": "VALIDATION_FAILED",
  "request_id": "req-7",
  "errors": [
    {"pointer": "/email", "detail": "Must be an e-mail address."},
    {"pointer": "/qty", "detail": "Must be 1-99."}
  ]
}
```

An unexpected error, even one whose message contains a connection string with a password, returns only the generic body below, while the log gets one error record with the full cause chain and the password redacted:

```json
{
  "type": "about:blank",
  "title": "Internal Server Error",
  "status": 500,
  "detail": "An unexpected error occurred. Quote the request ID if you contact support.",
  "instance": "/orders/42",
  "request_id": "req-9"
}
```

The boundary catches `Exception`, not `BaseException`, so cancellation passes through:

```python
def handle(operation, *, request_id, instance):
    try:
        body = operation()
    except Exception as error:  # not BaseException: cancellation and exits propagate
        return respond_to(error, request_id=request_id, instance=instance)
    return Response(200, body, {"Content-Type": "application/json"})
```

A permission check fails closed: only an explicit `True` allows, and an outage becomes a retryable 503 with the cause kept:

```python
try:
    decision = store.allowed(user, action, resource)
except (ConnectionError, TimeoutError) as error:
    raise DependencyUnavailable("The permission check is unavailable. Try again.") from error
if decision is not True:
    raise Forbidden("You do not have permission to do this.")
```

Equivalent idioms in other languages (reference, not executed in this repository):

| Language | Keep the cause | Cancellation and deadlines | Cleanup |
| --- | --- | --- | --- |
| Go | `fmt.Errorf("load order %d: %w", id, err)`; inspect with `errors.Is` and `errors.As`; combine with `errors.Join` | Pass `context.Context`; return `ctx.Err()` when it is done | `defer`; `recover()` only at goroutine and handler boundaries |
| TypeScript and JavaScript | `new Error("load order failed", { cause: err })`; `AggregateError` for several | Pass an `AbortSignal` (`AbortSignal.timeout(ms)`); rethrow `AbortError` | `finally`; handle every promise rejection |
| Java | `new OrderException("load order failed", cause)` | Restore the flag with `Thread.currentThread().interrupt()` after `InterruptedException` | `try`-with-resources |
| C# | Inner exception; rethrow with `throw;`, not `throw ex;` | Pass a `CancellationToken`; let `OperationCanceledException` propagate | `using` and `await using` |
| Rust | `Result<T, E>` with `?`; a cause via `source()` | Drop the future, or check a cancellation token | RAII (`Drop`) |

## Anti-patterns

- Returning success (HTTP 200, an empty list, `null`) after a failure, a timeout, or a cancellation.
- Empty catch blocks, `except: pass`, and catching `BaseException` or `Throwable` in ordinary code.
- Logging the same error at every layer, or logging and rethrowing at each level.
- Sending exception messages, stack traces, or SQL errors to clients; different responses for "not found" and "not yours" on sensitive resources.
- Failing open: allowing an action because the permission service, token check, or rate limiter failed.
- Committing each step of a multi-step change separately; reporting a batch as successful when some items failed.
- Retrying validation errors, defects, or non-idempotent requests; retrying without a deadline.
- Parsing error message text to decide what to do; reusing an error code for a different meaning.
- `return` inside `finally`, which silently discards the exception being raised.

## Security considerations

Error responses are a reconnaissance tool: verbose errors reveal technologies, queries, and paths, and different errors for existing and missing resources allow enumeration. Errors in security checks must deny. Error paths must release resources and locks, because attackers trigger errors deliberately to exhaust them (an OWASP A10 scenario). Logs of failures often contain the inputs that caused them, so redaction applies to error logs as much as to request logs. Rate-limit expensive error paths (failed logins, invalid tokens) as well as successful ones. See [API security](../06-security/api-security.md).

## Performance considerations

Error paths run under the worst conditions, often during an incident when error volume spikes. Avoid expensive work on them: capturing stack traces for expected client errors, synchronous calls to report errors, and logging every identical failure. Summarize repeated errors and sample their tracebacks. In languages where exceptions are costly, use result values for expected outcomes on hot paths. Fast, well-classified failures (an early 429 or 503 with `Retry-After`) protect the system better than slow ones; see [overload and graceful degradation](../12-reliability-and-sre/overload-and-degradation.md).

## Testing requirements

- Tests for every expected error: the status, code, body, and headers a client sees.
- A test that an unexpected error with sensitive text in its message produces the generic body and a redacted log record.
- Tests that security checks deny on errors, timeouts, and unexpected values.
- Tests that failures part-way through multi-step changes leave no partial state, and that batches report per-item results.
- Tests that cancellation and deadlines propagate and are not reported as success or as a server error.
- Fault injection for dependencies (refused connections, timeouts, malformed responses) in integration tests.

## AI agent instructions

Trace how each error travels from where it occurs to what the caller and the logs see before changing error handling. Do not add broad catches, empty catch blocks, or fallbacks that return success; if a failure cannot be handled where it occurs, let it propagate to the boundary. Keep causes when wrapping. Never include secrets, personal data, or internal details in error messages you write. When a security check can fail, make it deny. Add tests for the error paths you change, including one that shows the old behavior was wrong when fixing a bug, and report which error paths remain untested.

## Verification checklist

- [ ] Failure classes defined with status, code, retry rule, and log level.
- [ ] Typed errors with stable, documented codes; clients branch on codes, not text.
- [ ] HTTP errors use RFC 9457 problem details, including framework-generated errors.
- [ ] No internal details, secrets, or other users' data in responses; sensitive existence hidden.
- [ ] Causes kept when wrapping; broad catches only at boundaries; no empty catches.
- [ ] One global handler per entry point; each failure logged once, redacted.
- [ ] Security checks fail closed.
- [ ] Multi-step changes atomic or compensated; batches report per-item results; unknown outcomes reconciled.
- [ ] Retries only for transient errors on idempotent operations, bounded and deadline-aware.
- [ ] Deadlines and cancellation propagate; no `return` in `finally`; resources released on every path.
- [ ] Error paths tested, including fault injection.

## References

- [OWASP Top 10:2025, A10 Mishandling of Exceptional Conditions](https://top10.owasp.org/2025/A10_2025-Mishandling_of_Exceptional_Conditions/) (checked 2026-12-07)
- [RFC 9457: Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) (July 2023; checked 2026-12-07)
- [OWASP Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html) (checked 2026-12-07)
- [Google AIP-193: Errors](https://google.aip.dev/193) (checked 2026-12-07)
- [Python: asyncio exceptions](https://docs.python.org/3/library/asyncio-exceptions.html) and [coroutines and tasks](https://docs.python.org/3/library/asyncio-task.html) (documentation for 3.15.2; checked 2026-12-07)
- [PEP 765: Disallow return/break/continue that exit a finally block](https://peps.python.org/pep-0765/) (final, Python 3.14; checked 2026-12-07)
- [The Go Blog: Working with errors in Go 1.13](https://go.dev/blog/go1.13-errors) (checked 2026-12-07)
- [MDN: Error cause](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Error/cause) (checked 2026-12-07)

## Last reviewed

2026-12-07. Sources checked on that date. The language idioms table outside Python is drawn from general language documentation and is not executed here. Review again when the OWASP Top 10 or RFC 9457 is revised, or when a supported language changes its error or cancellation model.
