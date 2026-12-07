---
id: technology.language.python
status: draft
owner: Python Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Python

## Version context

- Status on 2026-12-07 (devguide.python.org/versions): **3.15** is in bug-fix support (3.15.2, first release 2026-10-09, end of life scheduled 2031-10); **3.14** is in bug-fix support (3.14.10, end of life scheduled 2030-10); **3.13** (3.13.18) and **3.12** (3.12.16) are in security-fix-only support (end of life scheduled 2029-10 and 2028-10); 3.16 is in development. Dates in italics on the source page are scheduled and can change.
- Use a version in bug-fix support for new applications (3.14 or 3.15, after your dependencies support it) and plan an upgrade at least yearly. Do not start new work on a security-only version. Declare the range in `requires-python` and test every version you claim.
- Pin the interpreter in the container image or tooling configuration (`.python-version`) and the dependencies in a lock file. Python 3.13 and later include the experimental free-threaded and JIT builds; do not use them in production without testing every dependency.
- Tested versions: Python 3.13.18, pytest 9.2.0, ruff 0.17.6, mypy 2.4.1 (see [language examples](../../examples/languages/README.md)). The newer 3.14 and 3.15 lines were not available in the test environment; re-run the tests on the version you deploy.

## Recommended architecture and structure

- For distributable code, use a `pyproject.toml` project with a `src/` layout so tests import the installed package rather than the repository root. Keep domain logic apart from web, persistence, and command-line adapters.
- Model data with frozen dataclasses (`@dataclass(frozen=True, slots=True)`), `typing.Literal`, and union result types (`Ok | Failed`) instead of loose dictionaries.
- Validate at boundaries: HTTP bodies, queue messages, configuration, files, and database rows. Use a validation library (Pydantic, msgspec) or hand-written parsers as in the example. Type hints do not validate runtime values.
- Separate I/O from decisions so the decision logic is a pure function you can test without a network or a clock.

## Backend standards mapping

Apply the shared [backend baseline](../../04-backend/backend-baseline.md), [API design](../../04-backend/api-design.md), [data integration](../../04-backend/data-integration.md), [background processing](../../04-backend/background-processing.md), and [observability](../../04-backend/observability.md). Use context managers for connection and transaction lifetime. In asyncio code, propagate cancellation and deadlines (`asyncio.timeout`), and do not block the event loop with synchronous database, filesystem, or CPU-heavy work. See the [FastAPI guide](../backend/fastapi.md) and the [secure FastAPI example](../../examples/secure-fastapi/README.md).

## Conventions and typing

- Follow PEP 8 through the formatter and linter (`ruff format`, `ruff check`). Enable at least the rule families `E, F, I, B, UP, S, SIM, C4, PT, RUF, ASYNC`; `S` (flake8-bandit rules) catches shell injection, `eval`, and unsafe deserialization.
- Type-check public interfaces and complex flows with `mypy --strict` or pyright, and run it in CI. Treat `# type: ignore` as a reviewed exception with the error code.
- `bool` is a subclass of `int`: `isinstance(True, int)` is true, so reject it explicitly when you mean a number. Use `Decimal` built from strings for money, never `float` (`0.1 + 0.2 != 0.3`).
- Do not use mutable default arguments; do not catch bare `Exception` and return success; catch the narrowest exception and chain with `raise ... from exc`.
- Text: `len(str)` counts code points; a user-perceived character may be several. Normalize (`unicodedata.normalize`) before comparing identifiers. Use `pathlib` for paths and open files with an explicit `encoding="utf-8"`.
- Use `Final`, `Literal`, `Protocol`, and `match` statements where they make states explicit.

## Dependencies and security

- Use an isolated environment per project and a reproducible lock (`uv lock`, `pip-compile`, or `pip freeze` with hashes). Install with the lock in CI; run `pip-audit` and `pip check`.
- Never pass user input to `eval`, `exec`, `pickle.loads`, `yaml.load` (use `safe_load`), `subprocess` with `shell=True`, or `os.system`. Run subprocesses with an argument list, a timeout, `check=True`, and a minimal environment, as in the example `run()` (a test shows `;` and `&&` staying inert data).
- Parameterize SQL; never format it with f-strings ([database baseline](../../05-databases/database-baseline.md)). Keep secrets out of source, logs, and tracebacks; use `secrets` for tokens and `hmac.compare_digest` for comparisons.
- Validate and bound untrusted input (size, depth, count) and set timeouts on every network call (`requests`/`httpx` have none by default or long defaults).

## Testing and performance

- Use pytest; parametrize with shared vectors (the example reads the same JSON file as the other eight language examples; two vectors added later showed this parser treating `null` as a missing field, fixed with a sentinel); isolate the filesystem (`tmp_path`), clock, randomness, and network. Run on every supported Python version in CI.
- Write tests that can fail: the example removes the `bool` guard and shell-free execution to confirm tests catch it.
- Profile first (`cProfile`, `py-spy`, `tracemalloc`). Pick threads for blocking I/O, processes for CPU-bound work, and asyncio for many concurrent I/O waits; do not mix them without a plan. Avoid import-time side effects and unbounded caches.

## Deployment and anti-patterns

- Build an immutable wheel or container image with pinned dependencies, run as a non-root user, set `PYTHONDONTWRITEBYTECODE` and `PYTHONUNBUFFERED` as needed, and handle `SIGTERM` for graceful shutdown. Use a production server (Uvicorn, Gunicorn) rather than a development server.
- Anti-patterns: bare `except:`/`except Exception: pass`; global mutable state; mutable default arguments; `float` money; trusting type hints at boundaries; `shell=True`; unpinned dependencies; running tests only on one Python version; blocking calls inside `async def`.

## Production readiness

- [ ] Supported Python version (bug-fix tier for new work) declared, pinned, and tested in CI; dependencies locked.
- [ ] Runtime validation of all external data; type check and lint pass in strict mode.
- [ ] No unsafe execution or deserialization paths; subprocess and network calls have timeouts.
- [ ] Tests cover boundaries, failures, and concurrency; audit passes.
- [ ] Container runs as non-root with graceful shutdown, health checks, and structured logs.

## Implementation example

```python
def parse_quantity(value: object) -> int:
    """bool is a subclass of int, so reject it explicitly."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError("quantity must be a positive integer")
    return value

def run(args: Sequence[str], *, timeout: float = 5.0) -> str:
    completed = subprocess.run(list(args), capture_output=True, text=True, timeout=timeout, check=True,
                               env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"})
    return completed.stdout
```

The shared-vector parser, `Decimal` money, and the subprocess wrapper are in [`examples/languages/python`](../../examples/languages/README.md): 45 passing tests, clean Ruff format and lint, and `mypy --strict` clean. Removing the `bool` check, and switching to `shell=True`, each failed a test (the latter was also flagged by Ruff rule S602).

## References

- [Python documentation](https://docs.python.org/3/); checked 2026-12-07.
- [Python versions and support status](https://devguide.python.org/versions/).
- [Python: typing](https://docs.python.org/3/library/typing.html) and [subprocess security considerations](https://docs.python.org/3/library/subprocess.html#security-considerations).
- [PEP 8](https://peps.python.org/pep-0008/) and [Python Packaging User Guide](https://packaging.python.org/).
- [Ruff rules](https://docs.astral.sh/ruff/rules/) and [mypy documentation](https://mypy.readthedocs.io/).
- [pytest documentation](https://docs.pytest.org/).
- PyPI data for `ruff`, `mypy`, and `pytest`, read 2026-12-07.
- Executable evidence: [language examples](../../examples/languages/README.md).

## Last reviewed

2026-12-07
