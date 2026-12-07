"""A small mutation-testing runner: plant one bug at a time and see if tests notice.

Each mutation replaces one exact snippet in a copy of the project and runs the
test command. A mutation is caught when the command fails (or times out). The
score is the share of mutations caught; a survivor points at behavior that no
test checks. Real projects use a tool for their language (mutmut, PIT,
Stryker); this runner shows the idea and was used for the repository's examples.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

IGNORED = shutil.ignore_patterns(
    ".pytest_cache", ".mypy_cache", ".ruff_cache", "__pycache__", ".venv"
)


@dataclass(frozen=True, slots=True)
class Mutation:
    path: str  # relative to the project
    old: str
    new: str
    label: str


class Outcome(StrEnum):
    CAUGHT = "caught"
    SURVIVED = "survived"
    INVALID = "invalid"  # the snippet is not in the file exactly once


@dataclass(frozen=True, slots=True)
class Result:
    mutation: Mutation
    outcome: Outcome


def run(
    project: Path, mutations: Sequence[Mutation], command: Sequence[str], timeout: float = 120
) -> list[Result]:
    results = []
    with tempfile.TemporaryDirectory() as scratch:
        for mutation in mutations:
            work = Path(scratch) / "work"
            shutil.rmtree(work, ignore_errors=True)
            shutil.copytree(project, work, ignore=IGNORED)
            target = work / mutation.path
            text = target.read_text(encoding="utf-8")
            if text.count(mutation.old) != 1:
                results.append(Result(mutation, Outcome.INVALID))
                continue
            target.write_text(text.replace(mutation.old, mutation.new), encoding="utf-8")
            try:
                completed = subprocess.run(  # noqa: S603 - the command comes from the caller
                    list(command), cwd=work, capture_output=True, timeout=timeout, check=False
                )
                caught = completed.returncode != 0
            except subprocess.TimeoutExpired:
                caught = True  # a test that hangs on the bug still noticed it
            results.append(Result(mutation, Outcome.CAUGHT if caught else Outcome.SURVIVED))
    return results


def score(results: Sequence[Result]) -> float:
    """Share of valid mutations that were caught."""
    valid = [r for r in results if r.outcome is not Outcome.INVALID]
    if not valid:
        raise ValueError("no valid mutations")
    return sum(r.outcome is Outcome.CAUGHT for r in valid) / len(valid)
