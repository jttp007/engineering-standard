"""The Terraform module is formatted, validates with the locked provider, and passes its tests."""

from __future__ import annotations

import os
import shutil
import subprocess

import pytest
from conftest import ROOT

MODULE = ROOT / "terraform"

pytestmark = pytest.mark.skipif(
    shutil.which("terraform") is None and os.environ.get("REQUIRE_TERRAFORM") != "1",
    reason="terraform is not installed",
)


def terraform(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["terraform", f"-chdir={MODULE}", *args],
        capture_output=True, text=True, check=False, timeout=600,
        env={**os.environ, "TF_IN_AUTOMATION": "1", "NO_COLOR": "1"},
    )  # fmt: skip


@pytest.fixture(scope="module")
def initialized() -> None:
    # -lockfile=readonly: fail rather than silently change the committed provider selection.
    result = terraform("init", "-backend=false", "-input=false", "-lockfile=readonly")
    assert result.returncode == 0, result.stdout + result.stderr


def test_formatting() -> None:
    result = terraform("fmt", "-check", "-recursive", "-diff")
    assert result.returncode == 0, result.stdout


def test_validate(initialized: None) -> None:
    result = terraform("validate", "-no-color")
    assert result.returncode == 0, result.stdout + result.stderr


def test_module_tests_pass(initialized: None) -> None:
    result = terraform("test", "-no-color")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "13 passed, 0 failed" in result.stdout
