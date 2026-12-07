"""Each Terraform module is formatted, validates with the locked provider, and passes its tests."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest
from conftest import ROOT

# Module directory -> the number of `terraform test` runs it must pass.
MODULES = {"terraform": 13, "terraform-dns": 11, "terraform-site": 9}

pytestmark = pytest.mark.skipif(
    shutil.which("terraform") is None and os.environ.get("REQUIRE_TERRAFORM") != "1",
    reason="terraform is not installed",
)


def terraform(module: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["terraform", f"-chdir={module}", *args],
        capture_output=True, text=True, check=False, timeout=600,
        env={**os.environ, "TF_IN_AUTOMATION": "1", "NO_COLOR": "1"},
    )  # fmt: skip


@pytest.fixture(scope="module", params=sorted(MODULES))
def module(request: pytest.FixtureRequest) -> Path:
    path: Path = ROOT / request.param
    # -lockfile=readonly: fail rather than silently change the committed provider selection.
    result = terraform(path, "init", "-backend=false", "-input=false", "-lockfile=readonly")
    assert result.returncode == 0, result.stdout + result.stderr
    return path


def test_formatting(module: Path) -> None:
    result = terraform(module, "fmt", "-check", "-recursive", "-diff")
    assert result.returncode == 0, result.stdout


def test_validate(module: Path) -> None:
    result = terraform(module, "validate", "-no-color")
    assert result.returncode == 0, result.stdout + result.stderr


def test_module_tests_pass(module: Path) -> None:
    result = terraform(module, "test", "-no-color")
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"{MODULES[module.name]} passed, 0 failed" in result.stdout
