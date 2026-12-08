"""Fixtures that run real git in throwaway repositories, isolated from the user's configuration."""

from __future__ import annotations

import os
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest


class Git:
    def __init__(self, home: Path) -> None:
        self.home = home
        config = home / "gitconfig"
        config.write_text(
            "[init]\n\tdefaultBranch = main\n"
            "[user]\n\tname = Test Author\n\temail = author@example.com\n"
            "[commit]\n\tgpgsign = false\n"
            '[protocol "file"]\n\tallow = always\n'
            "[advice]\n\tdetachedHead = false\n"
        )
        self.env = {
            "PATH": os.environ["PATH"],
            "HOME": str(home),
            "LANG": "C",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": str(config),
            "GNUPGHOME": str(home / "gnupg"),
        }

    def run(
        self, repo: Path, *args: str, check: bool = True, input: str | None = None
    ) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(
            ["git", *args], cwd=repo, env=self.env, capture_output=True, text=True, input=input
        )
        if check and result.returncode != 0:
            raise AssertionError(f"git {' '.join(args)} failed:\n{result.stdout}\n{result.stderr}")
        return result

    def out(self, repo: Path, *args: str) -> str:
        return self.run(repo, *args).stdout.strip()

    def init(self, path: Path, *, bare: bool = False) -> Path:
        path.mkdir(parents=True)
        self.run(path, "init", "--quiet", *(["--bare"] if bare else []))
        return path

    def commit(self, repo: Path, files: dict[str, str], message: str) -> str:
        for name, content in files.items():
            target = repo / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content)
            self.run(repo, "add", name)
        self.run(repo, "commit", "--quiet", "-m", message)
        return self.out(repo, "rev-parse", "HEAD")


@pytest.fixture
def git(tmp_path: Path) -> Git:
    home = tmp_path / "home"
    home.mkdir()
    return Git(home)


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    path = tmp_path / "work"
    path.mkdir()
    return path


@pytest.fixture
def remote_with_clone(git: Git, workspace: Path) -> Callable[[str], Path]:
    """A bare remote with one commit on main, and a factory for clones of it."""
    remote = git.init(workspace / "remote.git", bare=True)
    seed = git.init(workspace / "seed")
    git.commit(seed, {"README.md": "start\n"}, "docs: start")
    git.run(seed, "remote", "add", "origin", str(remote))
    git.run(seed, "push", "--quiet", "origin", "main")

    def clone(name: str) -> Path:
        path = workspace / name
        git.run(workspace, "clone", "--quiet", str(remote), name)
        return path

    return clone
