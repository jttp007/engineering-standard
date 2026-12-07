# Error-handling examples

Executable evidence for the [error handling standard](../../02-development/error-handling.md). The code uses only the Python standard library (SQLite for the transfer example). Each module isolates one rule, and the tests show the rule holding and, where a common defect exists, what goes wrong without it.

## What it contains

| File | What it does |
| --- | --- |
| `errs/domain.py` | Typed errors for expected outcomes, each with a stable code, an HTTP status, a fixed title, and a detail written for the client; field-level validation errors with JSON Pointers; and which errors are retryable (only transient ones, never defects). |
| `errs/problem.py` | Turns typed errors into RFC 9457 problem details (`application/problem+json`, a type URI per code, `Retry-After` for 429 and 503, `WWW-Authenticate` for 401, `Cache-Control: no-store`), and gives every unexpected error the same generic 500 body. |
| `errs/boundary.py` | The single place where failures become responses and log records: each failure logged once (client errors without a traceback, defects with the full cause chain), the most relevant error chosen from concurrent failures, the request's own deadline reported as 504, and only `Exception` caught, so cancellation and interrupts pass through. |
| `errs/redact.py` | Removes passwords, tokens, URL credentials, and card numbers (checked with the Luhn algorithm) from log messages and formatted tracebacks. |
| `errs/operations.py` | Failing safely part-way through work: a permission check that denies when it cannot be completed (and the fail-open defect), per-item results for batches, and a money transfer in one transaction (and the step-by-step defect that loses money). |

## What the tests check

| Test file | Checks |
| --- | --- |
| `test_problem.py` (19) | The full problem body for a validation failure with two fields; seven expected errors map to their status, type URI, and headers; codes are unique and in upper snake case; request-specific values go in metadata; the generic 500 body; only transient errors are retryable. |
| `test_redact.py` (9) | Seven forms of secrets and card numbers are redacted (key-value, quoted JSON, bearer tokens, connection URLs, spaced and dashed card numbers); ordinary long numbers are kept; the logging filter redacts both the message and the traceback while keeping the exception type. |
| `test_boundary.py` (13) | An unexpected error with a password in its message returns a body without the password, the URL, the exception type, or a traceback; it is logged once, with its cause and without the password; expected errors are logged once without a traceback; an interrupt is not turned into a response; concurrent failures in a task group report the defect first, otherwise the most severe error, and log each failure once; nested exception groups are flattened; the request deadline gives 504 while a raw timeout from inside a dependency is a defect (500); cancellation propagates and logs nothing, while a handler that catches `BaseException` swallows it; a `return` in `finally` discards an exception, and Python 3.14 warns about it (PEP 765). |
| `test_operations.py` (18) | Only an explicit `True` grants permission; five other answers deny; an outage of the policy store raises a retryable 503 error with the cause kept; a bug in the store is not an approval; the fail-open version allows in both cases; batches report complete, partial (with per-item codes and no defect text), or failed; a transfer that fails after the debit, after the credit, for lack of funds, or for a zero amount changes no balance; committing step by step loses money when the credit fails. |

## Run it

Python 3.12 or newer. The package itself has no dependencies; the lock file pins the test tools.

```bash
cd examples/error-handling
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.lock
pytest && ruff format --check . && ruff check . && mypy
```

## Recorded result

On 2026-12-07 in a Linux container: 59 passed on Python 3.14.6 and on Python 3.12.3. Tools: pytest 9.2.0, Ruff 0.17.6, mypy 2.4.1 (strict).

Thirty-three mutations each failed at least one test: the synchronous boundary catching `BaseException`; the asynchronous boundary catching `BaseException`; expected errors logged as errors; the traceback not logged; defects not outranking expected errors; the first concurrent error reported instead of the most severe; nested groups not flattened; every timeout treated as the request deadline; only the first concurrent failure logged; the generic detail changed; a custom type for internal errors; no `Retry-After` on 503; no `WWW-Authenticate` on 401; the wrong media type; empty metadata always sent; defects marked retryable; an empty validation failure allowed; the wrong Luhn digits doubled; every long number redacted; tracebacks not redacted; URL passwords kept; bearer tokens kept; log messages not redacted; truthy junk granting permission; an outage failing open; total failure reported as partial; partial failure reported as complete; defect text sent to the client; batch defects not logged; a transfer without a transaction; overdrafts allowed; an unknown target ignored; and zero-amount transfers allowed. None survived the first version of the tests.

## Limits

- The boundary is a function, not a web framework: real services register the same logic as the framework's exception handler (for example FastAPI exception handlers, Spring's `@ControllerAdvice` with `ProblemDetail`, or ASP.NET Core's `UseExceptionHandler` with problem details) and must check that the framework's own errors (routing, body parsing, size limits) produce the same problem format.
- Redaction uses patterns and catches only the forms it knows; it is a second line of defence. The first is not putting secrets into exception messages and log calls at all.
- The transfer runs on SQLite in one process. Distributed operations cannot use one transaction and need idempotency, an outbox, or a saga instead (see [distributed systems](../../01-architecture/distributed-systems.md)).
- Retries themselves (backoff, jitter, budgets, `Retry-After`) are exercised in the [networking examples](../networking/README.md), not here.
