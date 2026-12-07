# Testing examples

Executable evidence for the [testing strategy](../../10-testing-and-quality/testing-strategy.md). Each module shows one technique the standard requires and what it finds that ordinary example tests miss: property-based tests, a flaky-test detector with a quarantine policy, consumer-driven contract checks with compatibility rules, and a small mutation-testing runner. The property tests run with a fixed Hypothesis profile in CI, so every run checks the same inputs.

## What it contains

| File | What it does |
| --- | --- |
| `qa/intervals.py` | Merges booked time ranges (half-open, so touching ranges merge), plus `merge_naive`, the same function with a bug that typical example tests do not reach: a range entirely inside the previous one shortens it. |
| `qa/flaky.py` | Finds flaky tests (tests that both pass and fail on the same commit) and their flake rates, checks quarantine entries against the policy (owner, tracking issue, at most 30 days, not expired), and gates a merge: quarantined failures are reported but do not block, and an expired or ownerless quarantine blocks again. |
| `qa/contract.py` | Checks provider messages against what each consumer reads (extra fields ignored; JSON booleans are not numbers) and lists breaking schema changes, which depend on direction: removing or weakening a response field breaks readers, while a new or newly required request field breaks senders. |
| `qa/mutation.py` | Plants one bug at a time in a copy of a project, runs its tests, and reports which mutations were caught, survived, or could not be applied; a timeout counts as caught. |
| `tests/fixtures/shop/` | A one-function project (a 10 % discount at or above 100.00) with a weak test file and a strong one, used to show what mutation testing reveals. |
| `tests/conftest.py` | Hypothesis profiles: `repro` (the default: derandomized, no example database, no deadline) and `explore` (2,000 examples per property), chosen with `HYPOTHESIS_PROFILE`. |

## What the tests check

| Test file | Checks |
| --- | --- |
| `test_intervals.py` (15) | Five typical examples (empty, single, touching, overlapping, unsorted with a gap) pass for both the correct and the buggy merge; empty and reversed ranges are refused; three properties hold for every generated input (merged ranges are sorted with gaps between them, cover exactly the booked time, and are idempotent and order-independent); a property search finds the bug the examples missed and shrinks it to two ranges, one inside the other. |
| `test_flaky.py` (10) | Only tests that pass and fail on the same commit are flaky (a broken test and a regression are not), with the right flake rate; a complete quarantine passes the policy; missing owner, missing issue, more than 30 days, and expiry are each reported; quarantined failures do not block while other failures do; an expired or ownerless quarantine blocks again; a quarantine is valid through its last day. |
| `test_contract.py` (15) | A real response satisfies each consumer; extra fields are ignored; removing a field breaks only the consumers that read it; type changes are caught, including `true` sent as a number and `1` sent as a boolean; unknown types are refused; ten schema changes are classified as compatible or breaking by direction. |
| `test_mutation.py` (6) | The fixture tests pass without mutations; the weak tests miss the boundary and the negative-total check; the strong tests catch all three mutations; snippets that are missing or ambiguous are reported as invalid and left out of the score (one in three caught for the weak tests); a mutation that hangs the tests counts as caught; the original project is never modified. |

## Run it

Python 3.12 or newer. The package itself has no dependencies; the lock file pins Hypothesis and the test tools.

```bash
cd examples/testing
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.lock
pytest && ruff format --check . && ruff check . && mypy
```

To search new inputs instead of the fixed CI set, run `HYPOTHESIS_PROFILE=explore pytest tests/test_intervals.py`. A failure found that way is added as an explicit example (`@example`) so that CI keeps checking it.

## Recorded result

On 2026-12-07 in a Linux container: 46 passed on Python 3.14.6 and on Python 3.12.3. Tools: pytest 9.2.0, Hypothesis 6.170.32, Ruff 0.17.6, mypy 2.4.1 (strict).

Twenty mutations of the example's own code each failed at least one test: a contained range shortens the merge; input not sorted; touching ranges kept apart; empty ranges accepted; broken tests called flaky; the quarantine limit doubled; the expiry day off by one in the policy; the expiry day off by one in the gate; an ownerless quarantine honored; no tracking issue required; booleans passing as numbers; response field removal allowed; every required request field flagged; optional request additions flagged; a weakened response field allowed; types not checked; ambiguous snippets accepted; hangs counted as survivors; invalid mutations scored; and the original project modified. Two of them (the expiry day off by one in the policy, and ambiguous snippets accepted) survived the first version of the tests, which were then strengthened.

## Limits

- The property tests run a fixed, derandomized set of inputs in CI for reproducibility; new inputs are found only by running the `explore` profile, locally or in a scheduled job.
- The contract checks cover field presence and basic JSON types. Real contract testing uses a schema language (OpenAPI, JSON Schema, Protocol Buffers, Avro) or a tool such as Pact, and also checks formats, enumerations, and status codes.
- The mutation runner applies hand-written mutations. Tools for a language (mutmut, PIT, Stryker, cargo-mutants) generate mutations systematically and run only the tests that cover each one.
- The flaky-test detector needs repeated runs on the same commit, which most CI histories record only for retries; a scheduled rerun of the main branch gives it more data.
