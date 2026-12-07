"""Shared fixtures. Docker tests skip without a Docker daemon unless REQUIRE_DOCKER=1 (CI)."""

from __future__ import annotations

import os
import shutil
import subprocess
import uuid
from collections.abc import Iterator, Mapping
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DOCKER_DIR = ROOT / "docker"
NGINX_DIR = ROOT / "nginx"
DEMO_IMAGE = "es-infra-demo:test"


def run(
    *args: str, check: bool = True, timeout: float = 300, env: Mapping[str, str] | None = None
) -> str:
    """Run a command with a timeout and return stdout plus stderr; raise on failure if check."""
    result = subprocess.run(
        list(args), capture_output=True, text=True, timeout=timeout, check=False, env=env
    )
    output = result.stdout + result.stderr
    if check and result.returncode != 0:
        raise AssertionError(f"{' '.join(args)} exited {result.returncode}:\n{output}")
    return output


def docker_available() -> bool:
    if shutil.which("docker") is None:
        return False
    return subprocess.run(["docker", "info"], capture_output=True, check=False).returncode == 0


def require_docker() -> None:
    if docker_available():
        return
    if os.environ.get("REQUIRE_DOCKER") == "1":
        pytest.fail("REQUIRE_DOCKER=1 but no Docker daemon is reachable")
    pytest.skip("no Docker daemon is reachable")


@pytest.fixture(scope="session")
def demo_image() -> str:
    require_docker()
    run("docker", "build", "--quiet", "--tag", DEMO_IMAGE, str(DOCKER_DIR))
    return DEMO_IMAGE


@pytest.fixture
def container_name() -> Iterator[str]:
    name = f"es-infra-{uuid.uuid4().hex[:10]}"
    yield name
    run("docker", "rm", "--force", name, check=False)


@pytest.fixture(scope="session")
def tls_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A throwaway self-signed certificate for app.example.test."""
    directory = tmp_path_factory.mktemp("tls")
    run(
        "openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256",
        "-nodes", "-days", "1", "-subj", "/CN=app.example.test",
        "-addext", "subjectAltName=DNS:app.example.test",
        "-keyout", str(directory / "key.pem"), "-out", str(directory / "cert.pem"),
    )  # fmt: skip
    # nginx runs as UID 101 in the container and must read the key; this key protects nothing.
    (directory / "key.pem").chmod(0o644)
    directory.chmod(0o755)
    return directory


@pytest.fixture(scope="session")
def nginx_stack(tls_dir: Path) -> Iterator[None]:
    require_docker()
    env = {**os.environ, "TLS_DIR": str(tls_dir)}
    compose = ("docker", "compose", "--project-directory", str(NGINX_DIR))
    try:
        run(*compose, "up", "--detach", "--build", "--wait", env=env)
        yield
    finally:
        run(*compose, "logs", "--no-color", check=False, env=env)
        run(*compose, "down", "--volumes", "--remove-orphans", check=False, env=env)
