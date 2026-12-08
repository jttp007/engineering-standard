"""Thin wrappers around the Docker CLI for throwaway, loopback-only database clusters."""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


class DockerError(RuntimeError):
    pass


def available() -> bool:
    if shutil.which("docker") is None:
        return False
    return subprocess.run(["docker", "info"], capture_output=True, check=False).returncode == 0


def docker(*args: str, check: bool = True, secret_env: dict[str, str] | None = None) -> str:
    """Run a docker command. Secret values travel by environment name, never in argv."""
    result = subprocess.run(
        ["docker", *args],
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, **(secret_env or {})},
    )
    if check and result.returncode != 0:
        raise DockerError(f"docker {args[0]} failed ({result.returncode}): {result.stderr.strip()}")
    return result.stdout


def remove(*names: str) -> None:
    for name in names:
        docker("rm", "-f", "-v", name, check=False)


def eventually(probe: Callable[[], T], *, timeout: float = 60, interval: float = 0.5, what: str = "") -> T:
    """Call probe until it returns a truthy value without raising, or fail after timeout seconds."""
    deadline = time.monotonic() + timeout
    last: Exception | None = None
    while time.monotonic() < deadline:
        try:
            value = probe()
            if value:
                return value
        except Exception as error:  # noqa: BLE001 - any failure means "not yet"
            last = error
        time.sleep(interval)
    raise TimeoutError(f"{what or 'condition'} not reached in {timeout} s; last error: {last!r}")
