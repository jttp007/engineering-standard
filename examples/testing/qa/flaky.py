"""Find flaky tests and enforce a quarantine policy.

A test is flaky when it both passes and fails on the same code. Quarantine
keeps a flaky test running and visible without blocking merges, but only with
an owner, a tracking issue, and an expiry date; when it expires, the test
blocks again.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, timedelta

MAX_QUARANTINE = timedelta(days=30)


@dataclass(frozen=True, slots=True)
class Run:
    test: str
    commit: str
    passed: bool


@dataclass(frozen=True, slots=True)
class Quarantine:
    test: str
    owner: str
    issue: str
    added: date
    expires: date


def flake_rates(runs: Iterable[Run]) -> dict[str, float]:
    """For each flaky test, the share of its runs that failed on a commit where it also passed."""
    outcomes: dict[tuple[str, str], list[bool]] = defaultdict(list)
    for run in runs:
        outcomes[(run.test, run.commit)].append(run.passed)
    total: dict[str, int] = defaultdict(int)
    flaky_failures: dict[str, int] = defaultdict(int)
    for (test, _), results in outcomes.items():
        total[test] += len(results)
        if True in results and False in results:
            flaky_failures[test] += results.count(False)
    return {test: flaky_failures[test] / total[test] for test in flaky_failures}


def policy_problems(entries: Iterable[Quarantine], today: date) -> list[str]:
    problems = []
    for entry in entries:
        if not entry.owner.strip():
            problems.append(f"{entry.test}: quarantine has no owner")
        if not entry.issue.strip():
            problems.append(f"{entry.test}: quarantine has no tracking issue")
        if entry.expires - entry.added > MAX_QUARANTINE:
            problems.append(f"{entry.test}: quarantine longer than {MAX_QUARANTINE.days} days")
        if entry.expires < today:
            problems.append(f"{entry.test}: quarantine expired on {entry.expires.isoformat()}")
    return problems


@dataclass(frozen=True, slots=True)
class Gate:
    blocking: tuple[str, ...]  # failures that stop the merge
    quarantined: tuple[str, ...]  # failures reported to their owners, not blocking

    @property
    def passed(self) -> bool:
        return not self.blocking


def gate(results: Mapping[str, bool], quarantine: Iterable[Quarantine], today: date) -> Gate:
    active = {e.test for e in quarantine if e.expires >= today and e.owner.strip()}
    failed = sorted(test for test, passed in results.items() if not passed)
    return Gate(
        blocking=tuple(t for t in failed if t not in active),
        quarantined=tuple(t for t in failed if t in active),
    )
