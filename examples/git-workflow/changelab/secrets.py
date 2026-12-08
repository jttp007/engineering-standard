"""Find credentials in the lines that commits add.

A scan of the files at the tip misses a secret that was added and removed again: the commit that
added it is still in history and in every clone. These functions scan each commit's own changes.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

PATTERNS = {
    "AWS access key ID": re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    "private key": re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |ENCRYPTED )?PRIVATE KEY-----"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36}\b"),
}
ZERO = "0" * 40


@dataclass(frozen=True)
class Finding:
    commit: str
    path: str
    kind: str


def scan_text(text: str) -> list[str]:
    return [kind for kind, pattern in PATTERNS.items() if pattern.search(text)]


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=repo, check=True, capture_output=True, text=True
    ).stdout


def new_commits(repo: Path, old: str, new: str) -> list[str]:
    """Commits a push introduces: old..new for an update, everything not already on a ref for a
    new branch. Deleting a ref (new is all zeros) introduces nothing."""
    if new == ZERO:
        return []
    if old == ZERO:
        return git(repo, "rev-list", "--reverse", new, "--not", "--all").split()
    return git(repo, "rev-list", "--reverse", f"{old}..{new}").split()


def scan_commit(repo: Path, commit: str) -> list[Finding]:
    """Scan the lines this commit adds, against its first parent (or the empty tree)."""
    diff = git(
        repo,
        "show",
        "--format=",
        "--unified=0",
        "--no-color",
        "--first-parent",
        "--no-ext-diff",
        commit,
    )
    findings: list[Finding] = []
    path = ""
    for line in diff.splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else line[4:]
        elif line.startswith("+") and not line.startswith("+++"):
            findings.extend(Finding(commit, path, kind) for kind in scan_text(line[1:]))
    return findings


def scan_push(repo: Path, updates: list[tuple[str, str, str]]) -> list[Finding]:
    findings: list[Finding] = []
    for old, new, _ref in updates:
        for commit in new_commits(repo, old, new):
            findings.extend(scan_commit(repo, commit))
    return findings
