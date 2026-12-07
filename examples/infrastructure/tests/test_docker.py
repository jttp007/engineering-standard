"""The Dockerfile builds cleanly, and the image behaves when run with production restrictions."""

from __future__ import annotations

import json
import shutil
import subprocess
import time
from pathlib import Path

from conftest import DOCKER_DIR, require_docker, run

HARDENED = (
    "--read-only",
    "--cap-drop=ALL",
    "--security-opt=no-new-privileges:true",
    "--pids-limit=64",
    "--memory=128m",
)
FAKE_SECRET = "not-a-real-token-4f9a"  # noqa: S105 (a marker string to search image layers for)
PINNED_BASE = next(
    line.split()[1]
    for line in (DOCKER_DIR / "Dockerfile").read_text(encoding="utf-8").splitlines()
    if line.startswith("FROM python:")
)


def wait_for_health(name: str, timeout: float = 30) -> str:
    deadline = time.monotonic() + timeout
    status = ""
    while time.monotonic() < deadline:
        status = run("docker", "inspect", "--format", "{{.State.Health.Status}}", name).strip()
        if status in ("healthy", "unhealthy"):
            break
        time.sleep(0.5)
    return status


def timed_stop(name: str, grace_seconds: int) -> tuple[float, int]:
    started = time.monotonic()
    run("docker", "stop", "--time", str(grace_seconds), name)
    elapsed = time.monotonic() - started
    code = int(run("docker", "inspect", "--format", "{{.State.ExitCode}}", name).strip())
    return elapsed, code


def test_dockerfile_passes_build_checks() -> None:
    require_docker()
    # The Dockerfile sets "check=error=true", so any build-check warning fails this command.
    output = run("docker", "build", "--check", str(DOCKER_DIR))
    assert "no warnings found" in output


def test_base_image_is_pinned_by_digest() -> None:
    assert "@sha256:" in PINNED_BASE


def test_runs_as_non_root_on_a_read_only_filesystem(demo_image: str, container_name: str) -> None:
    run("docker", "run", "--detach", "--name", container_name, *HARDENED, demo_image)
    assert wait_for_health(container_name) == "healthy"
    assert run("docker", "exec", container_name, "id", "-u").strip() == "10001"
    # Neither the code nor any other path is writable by the service.
    for path in ("/app/server.py", "/tmp/probe"):  # noqa: S108 (paths inside the container)
        result = subprocess.run(
            ["docker", "exec", container_name, "sh", "-c", f"echo x > {path}"],
            capture_output=True, text=True, check=False,
        )  # fmt: skip
        assert result.returncode != 0, path
        assert "Read-only file system" in result.stderr or "Permission denied" in result.stderr
    caps = run("docker", "exec", container_name, "grep", "CapEff", "/proc/1/status")
    assert caps.split()[1] == "0000000000000000"


def test_sigterm_stops_the_service_gracefully(demo_image: str, container_name: str) -> None:
    run("docker", "run", "--detach", "--name", container_name, *HARDENED, demo_image)
    assert wait_for_health(container_name) == "healthy"
    elapsed, code = timed_stop(container_name, grace_seconds=10)
    assert code == 0
    assert elapsed < 5, f"took {elapsed:.1f}s: SIGTERM was not handled"
    events = [
        json.loads(line)["event"] for line in run("docker", "logs", container_name).splitlines()
    ]
    assert events[-2:] == ["shutdown", "stopped"]


def test_shell_form_entrypoint_is_flagged_and_ignores_sigterm(
    tmp_path: Path, container_name: str
) -> None:
    require_docker()
    context = tmp_path / "shell-form"
    shutil.copytree(DOCKER_DIR, context)
    dockerfile = context / "Dockerfile"
    text = dockerfile.read_text(encoding="utf-8")
    text = text.replace(
        'ENTRYPOINT ["python", "/app/server.py"]', "ENTRYPOINT python /app/server.py"
    )
    dockerfile.write_text(text, encoding="utf-8")

    result = subprocess.run(
        ["docker", "build", "--check", str(context)], capture_output=True, text=True, check=False
    )
    assert result.returncode != 0
    assert "JSONArgsRecommended" in result.stdout + result.stderr

    # Built anyway, /bin/sh is PID 1 and does not pass SIGTERM on, so Docker waits and then kills.
    dockerfile.write_text(text.replace("# check=error=true", ""), encoding="utf-8")
    run("docker", "build", "--quiet", "--tag", "es-infra-demo:shell-form", str(context))
    run("docker", "run", "--detach", "--name", container_name, "es-infra-demo:shell-form")
    assert wait_for_health(container_name) == "healthy"
    elapsed, code = timed_stop(container_name, grace_seconds=2)
    assert code == 137  # SIGKILL
    assert elapsed >= 2


def test_build_args_leak_secrets_and_secret_mounts_do_not(tmp_path: Path) -> None:
    require_docker()
    (tmp_path / "token.txt").write_text(FAKE_SECRET, encoding="utf-8")
    (tmp_path / "Dockerfile.arg").write_text(
        f'FROM {PINNED_BASE}\nARG API_TOKEN\nRUN test -n "$API_TOKEN"\n', encoding="utf-8"
    )
    (tmp_path / "Dockerfile.secret").write_text(
        f"FROM {PINNED_BASE}\n"
        "RUN --mount=type=secret,id=api_token,required=true test -s /run/secrets/api_token\n",
        encoding="utf-8",
    )

    check = subprocess.run(
        ["docker", "build", "--check", "-f", str(tmp_path / "Dockerfile.arg"), str(tmp_path)],
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    assert "SecretsUsedInArgOrEnv" in check.stdout + check.stderr

    run(
        "docker", "build", "--quiet", "--tag", "es-infra-secret:arg",
        "--build-arg", f"API_TOKEN={FAKE_SECRET}",
        "-f", str(tmp_path / "Dockerfile.arg"), str(tmp_path),
    )  # fmt: skip
    run(
        "docker", "build", "--quiet", "--tag", "es-infra-secret:mount",
        "--secret", f"id=api_token,src={tmp_path / 'token.txt'}",
        "-f", str(tmp_path / "Dockerfile.secret"), str(tmp_path),
    )  # fmt: skip

    def image_contains_secret(tag: str) -> bool:
        history = run("docker", "history", "--no-trunc", tag)
        archive = subprocess.run(
            ["docker", "image", "save", tag], capture_output=True, check=True
        ).stdout
        return FAKE_SECRET in history or FAKE_SECRET.encode() in archive

    assert image_contains_secret("es-infra-secret:arg")
    assert not image_contains_secret("es-infra-secret:mount")
