"""actionlint and zizmor pass the safe workflow and report each planted problem in bad.yml."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from conftest import ROOT

WORKFLOWS = ROOT / "github-actions"
REPOSITORY_WORKFLOW = ROOT.parents[1] / ".github" / "workflows" / "validate.yml"


def zizmor_findings(path: Path, *extra: str) -> set[str]:
    # --offline: no GitHub API calls, so the result does not depend on a token or the network.
    result = subprocess.run(
        ["zizmor", "--offline", "--format", "json", *extra, str(path)],
        capture_output=True, text=True, check=False, timeout=120,
    )  # fmt: skip
    return {finding["ident"] for finding in json.loads(result.stdout or "[]")}


def actionlint(path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["actionlint", "-no-color", str(path)], capture_output=True, text=True, check=False
    )


@pytest.mark.parametrize(
    "path", [WORKFLOWS / "good.yml", REPOSITORY_WORKFLOW], ids=["good", "repo"]
)
def test_safe_workflows_pass_both_linters(path: Path) -> None:
    result = actionlint(path)
    assert result.returncode == 0, result.stdout
    assert zizmor_findings(path) == set()


def test_actionlint_reports_script_injection() -> None:
    result = actionlint(WORKFLOWS / "bad.yml")
    assert result.returncode != 0
    assert '"github.event.pull_request.title" is potentially untrusted' in result.stdout


def test_zizmor_reports_each_planted_problem() -> None:
    findings = zizmor_findings(WORKFLOWS / "bad.yml")
    assert {
        "template-injection",  # ${{ }} expanded inside run:
        "dangerous-triggers",  # pull_request_target
        "unpinned-uses",  # actions/checkout@v4
        "artipacked",  # checkout keeps the token in .git/config
    } <= findings
    # The pedantic persona also flags the blanket write token.
    assert "excessive-permissions" in zizmor_findings(WORKFLOWS / "bad.yml", "--persona=pedantic")
