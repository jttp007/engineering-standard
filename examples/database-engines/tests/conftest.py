"""Shared fixtures. Engine tests skip unless scripts/engines.sh has started throwaway engines."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = ROOT / ".engines.env"


def _load_env() -> dict[str, str]:
    values: dict[str, str] = {}
    if ENV_FILE.is_file():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.startswith("#"):
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip()
    values.update({k: v for k, v in os.environ.items() if k.startswith("ES_")})
    return values


ENGINE_ENV = _load_env()


def require(key: str) -> str:
    value = ENGINE_ENV.get(key)
    if not value:
        pytest.skip(f"{key} not set; run scripts/engines.sh up to start the throwaway engines")
    return value


def docker_exec(
    container: str, *args: str, stdin: bytes | None = None, secret_env: dict[str, str] | None = None
) -> bytes:
    """Run a client tool inside an engine container so client and server versions match.

    secret_env values are forwarded by name ("docker exec -e NAME"), so they never appear
    in a process argument list where other local users could read them.
    """
    if shutil.which("docker") is None:
        pytest.skip("docker is required for backup/restore tests")
    secret_env = secret_env or {}
    env_flags = [flag for name in secret_env for flag in ("-e", name)]
    result = subprocess.run(
        ["docker", "exec", "-i", *env_flags, container, *args],
        input=stdin,
        capture_output=True,
        check=False,
        env={**os.environ, **secret_env},
    )
    if result.returncode != 0:
        raise AssertionError(
            f"{args[0]} failed ({result.returncode}): {result.stderr.decode(errors='replace')}"
        )
    return result.stdout
