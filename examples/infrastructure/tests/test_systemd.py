"""systemd rates the hardened unit SAFE and the plain one UNSAFE; on a systemd host, the hardened
unit really starts, serves, runs without root, and stops cleanly."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import time
import urllib.request
from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import DOCKER_DIR, ROOT

UNITS = ROOT / "linux"
HARDENED = UNITS / "demo.service"
BASELINE = UNITS / "demo-baseline.service"

pytestmark = pytest.mark.skipif(
    shutil.which("systemd-analyze") is None, reason="systemd-analyze is not installed"
)


def exposure(unit: Path) -> float:
    result = subprocess.run(
        ["systemd-analyze", "security", "--offline=true", "--no-pager", str(unit)],
        capture_output=True, text=True, check=False, timeout=60,
    )  # fmt: skip
    match = re.search(r"Overall exposure level for \S+: ([0-9.]+)", result.stdout)
    assert match, result.stdout + result.stderr
    return float(match.group(1))


@pytest.mark.parametrize("unit", [HARDENED, BASELINE], ids=["hardened", "baseline"])
def test_units_pass_verify(unit: Path) -> None:
    result = subprocess.run(
        ["systemd-analyze", "verify", str(unit)], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr


def test_hardened_unit_is_rated_safe_and_the_baseline_unsafe() -> None:
    assert exposure(HARDENED) <= 2.0  # 0.9 "SAFE" with systemd 255
    assert exposure(BASELINE) >= 9.0  # 9.4 "UNSAFE"


def systemd_host() -> bool:
    if not Path("/run/systemd/system").is_dir():
        return False
    return subprocess.run(["sudo", "-n", "true"], capture_output=True, check=False).returncode == 0


@pytest.fixture
def running_unit() -> Iterator[str]:
    if not systemd_host():
        if os.environ.get("REQUIRE_SYSTEMD") == "1":
            pytest.fail("REQUIRE_SYSTEMD=1 but this is not a systemd host with passwordless sudo")
        pytest.skip("needs systemd as PID 1 and passwordless sudo (runs in CI)")
    name = "es-demo-hardened.service"

    def sudo(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["sudo", "-n", *args], capture_output=True, text=True, check=check, timeout=60
        )

    sudo("install", "-D", "-m", "0644", "-o", "root", "-g", "root",
         str(DOCKER_DIR / "app" / "server.py"), "/usr/local/lib/es-demo/server.py")  # fmt: skip
    # /run/systemd/system holds runtime units that disappear on reboot.
    sudo("install", "-m", "0644", str(HARDENED), f"/run/systemd/system/{name}")
    sudo("systemctl", "daemon-reload")
    sudo("systemctl", "start", name)
    try:
        yield name
    finally:
        print(sudo("journalctl", "--no-pager", "-u", name, check=False).stdout)
        sudo("systemctl", "stop", name, check=False)
        sudo("rm", "-f", f"/run/systemd/system/{name}", check=False)
        sudo("systemctl", "daemon-reload", check=False)


def get(url: str) -> bytes:
    # The host may have HTTP(S)_PROXY set; this request must go straight to localhost.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(url, timeout=5) as response:
        body: bytes = response.read()
        return body


def test_hardened_unit_runs_serves_and_stops(running_unit: str) -> None:
    deadline = time.monotonic() + 20
    body = b""
    while time.monotonic() < deadline:
        try:
            body = get("http://127.0.0.1:18090/")
            break
        except OSError:
            time.sleep(0.5)
    assert b'"service": "demo"' in body
    assert b'"uid": 0' not in body  # DynamicUser: not root

    def show(prop: str) -> str:
        return subprocess.run(
            ["systemctl", "show", "--value", "-p", prop, running_unit],
            capture_output=True, text=True, check=True,
        ).stdout.strip()  # fmt: skip

    assert show("ActiveState") == "active"
    assert show("NoNewPrivileges") == "yes"
    subprocess.run(["sudo", "-n", "systemctl", "stop", running_unit], check=True, timeout=30)
    assert show("ActiveState") == "inactive"
    assert show("Result") == "success"  # stopped by SIGTERM within TimeoutStopSec, not killed
