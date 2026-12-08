"""What git itself does to history, run in throwaway repositories. Each test is the evidence for
one rule in the Git and change management standard."""

from __future__ import annotations

import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

from changelab.secrets import scan_commit
from tests.conftest import Git

FAKE_KEY = "AKIA" + "Q" * 16  # matches the AWS key ID pattern; not a real key
HOOK = Path(__file__).resolve().parents[1] / "hooks" / "pre_receive.py"


def test_a_deleted_secret_stays_in_history_and_in_every_clone(git: Git, workspace: Path) -> None:
    repo = git.init(workspace / "repo")
    leaked = git.commit(
        repo, {"config.env": f"AWS_ACCESS_KEY_ID={FAKE_KEY}\n"}, "chore: add config"
    )
    git.run(repo, "rm", "--quiet", "config.env")
    git.commit(repo, {"README.md": "x\n"}, "fix: remove config")
    assert not (repo / "config.env").exists()
    clone = workspace / "clone"
    git.run(workspace, "clone", "--quiet", str(repo), "clone")
    # The tip is clean, but the commit that added the key is still in every copy.
    assert git.out(clone, "log", "--all", "--format=%H", "-S", FAKE_KEY).split() == [
        git.out(clone, "rev-parse", "HEAD"),
        leaked,
    ]
    assert FAKE_KEY in git.out(clone, "show", f"{leaked}:config.env")
    assert [f.kind for f in scan_commit(clone, leaked)] == ["AWS access key ID"]


def test_revert_adds_a_commit_and_a_merge_revert_needs_a_mainline(
    git: Git, workspace: Path
) -> None:
    repo = git.init(workspace / "repo")
    git.commit(repo, {"a.txt": "1\n"}, "feat: a")
    git.run(repo, "switch", "--quiet", "-c", "feature")
    git.commit(repo, {"b.txt": "1\n"}, "feat: b")
    git.run(repo, "switch", "--quiet", "main")
    git.commit(repo, {"c.txt": "1\n"}, "feat: c")
    git.run(repo, "merge", "--quiet", "--no-ff", "-m", "Merge feature", "feature")
    merge = git.out(repo, "rev-parse", "HEAD")
    refused = git.run(repo, "revert", "--no-edit", merge, check=False)
    assert refused.returncode != 0
    assert "is a merge but no -m option was given" in refused.stderr
    git.run(repo, "revert", "--no-edit", "-m", "1", merge)
    assert not (repo / "b.txt").exists()
    # History is kept: the merge and its revert are both there to read and to undo.
    assert git.out(repo, "rev-list", "--count", "HEAD") == "5"  # a, b, c, the merge, the revert


def test_the_remote_can_refuse_rewritten_history(
    git: Git, workspace: Path, remote_with_clone: Callable[[str], Path]
) -> None:
    git.run(workspace / "remote.git", "config", "receive.denyNonFastForwards", "true")
    alice = remote_with_clone("alice")
    git.commit(alice, {"a.txt": "1\n"}, "feat: a")
    git.run(alice, "push", "--quiet", "origin", "main")
    git.run(alice, "reset", "--quiet", "--hard", "HEAD~1")
    git.commit(alice, {"a.txt": "2\n"}, "feat: a, rewritten")
    pushed = git.run(alice, "push", "--force", "origin", "main", check=False)
    assert pushed.returncode != 0
    assert "non-fast-forward" in pushed.stderr


def test_force_with_lease_refuses_to_overwrite_work_it_has_not_seen(
    git: Git, workspace: Path, remote_with_clone: Callable[[str], Path]
) -> None:
    alice = remote_with_clone("alice")
    bob = remote_with_clone("bob")
    git.run(alice, "switch", "--quiet", "-c", "topic")
    git.commit(alice, {"a.txt": "1\n"}, "feat: a")
    git.run(alice, "push", "--quiet", "-u", "origin", "topic")
    # Bob adds to the shared branch; Alice has not fetched it.
    git.run(bob, "fetch", "--quiet")
    git.run(bob, "switch", "--quiet", "topic")
    bobs = git.commit(bob, {"b.txt": "1\n"}, "feat: b")
    git.run(bob, "push", "--quiet")
    git.run(alice, "commit", "--quiet", "--amend", "-m", "feat: a, amended")
    leased = git.run(alice, "push", "--force-with-lease", check=False)
    assert leased.returncode != 0
    assert "stale info" in leased.stderr
    assert git.out(workspace / "remote.git", "rev-parse", "topic") == bobs
    # A plain --force would have dropped Bob's commit.
    git.run(alice, "push", "--quiet", "--force")
    remote_log = git.out(workspace / "remote.git", "log", "--format=%H", "topic")
    assert bobs not in remote_log


def test_squash_merge_drops_the_branch_commits_and_a_merge_keeps_them(
    git: Git, workspace: Path
) -> None:
    repo = git.init(workspace / "repo")
    git.commit(repo, {"base.txt": "1\n"}, "docs: base")
    for strategy in ("merge", "squash"):
        git.run(repo, "switch", "--quiet", "-c", strategy, "main")
        tip = ""
        for n in range(3):
            tip = git.commit(repo, {f"{strategy}{n}.txt": "1\n"}, f"feat: {strategy} {n}")
        git.run(repo, "switch", "--quiet", "main")
        if strategy == "merge":
            git.run(repo, "merge", "--quiet", "--no-ff", "-m", "Merge branch", strategy)
            assert (
                git.run(repo, "merge-base", "--is-ancestor", tip, "main", check=False).returncode
                == 0
            )
        else:
            git.run(repo, "merge", "--quiet", "--squash", strategy)
            git.run(repo, "commit", "--quiet", "-m", "feat: squashed")
            # One new commit on main; the three branch commits are not in main's history.
            assert (
                git.run(repo, "merge-base", "--is-ancestor", tip, "main", check=False).returncode
                == 1
            )
    first_parent = git.out(repo, "log", "--first-parent", "--format=%s", "main").splitlines()
    assert first_parent == ["feat: squashed", "Merge branch", "docs: base"]


def test_small_commits_let_bisect_find_the_breaking_change(git: Git, workspace: Path) -> None:
    repo = git.init(workspace / "repo")
    commits = []
    for n in range(32):
        value = "broken" if n >= 21 else "ok"
        commits.append(
            git.commit(repo, {"status.txt": f"{value}\n", f"step{n}.txt": "x\n"}, f"feat: step {n}")
        )
    git.run(repo, "bisect", "start", commits[-1], commits[0])
    result = git.run(repo, "bisect", "run", "sh", "-c", "grep -qx ok status.txt")
    # Read the result from the ref, not the message: Git 2.43 prints "<hash> is the first bad
    # commit" and newer versions print "bisect found first 'bad' commit".
    assert git.out(repo, "rev-parse", "refs/bisect/bad") == commits[21]
    steps = result.stdout.count("running")
    assert steps <= 6  # about log2(31) builds instead of 31
    git.run(repo, "bisect", "reset")


@pytest.mark.skipif(shutil.which("gpg") is None, reason="gpg is not installed")
def test_signed_commits_verify_and_unsigned_or_unknown_keys_do_not(
    git: Git, workspace: Path
) -> None:
    gnupg = git.home / "gnupg"
    gnupg.mkdir(mode=0o700)

    def gpg(*args: str) -> str:
        return subprocess.run(
            ["gpg", "--batch", *args], env=git.env, check=True, capture_output=True, text=True
        ).stdout

    gpg(
        "--quick-gen-key",
        "--passphrase",
        "",
        "Test Author <author@example.com>",
        "ed25519",
        "sign",
        "1d",
    )
    fingerprint = next(
        line.split(":")[9]
        for line in gpg("--with-colons", "--list-secret-keys").splitlines()
        if line.startswith("fpr")
    )
    repo = git.init(workspace / "repo")
    git.run(repo, "config", "user.signingkey", fingerprint)
    signed = git.commit(repo, {"a.txt": "1\n"}, "feat: signed")
    git.run(repo, "commit", "--quiet", "--amend", "-S", "--no-edit")
    signed = git.out(repo, "rev-parse", "HEAD")
    assert git.run(repo, "verify-commit", signed, check=False).returncode == 0
    unsigned = git.commit(repo, {"b.txt": "1\n"}, "feat: unsigned")
    assert git.run(repo, "verify-commit", unsigned, check=False).returncode != 0
    # A verifier without the public key cannot trust the signature.
    gpg("--yes", "--delete-secret-and-public-key", fingerprint)
    assert git.run(repo, "verify-commit", signed, check=False).returncode != 0


def test_gitignore_does_not_untrack_a_file_that_is_already_committed(
    git: Git, workspace: Path
) -> None:
    repo = git.init(workspace / "repo")
    git.commit(repo, {".env": "TOKEN=placeholder\n"}, "chore: add env")
    (repo / ".gitignore").write_text(".env\n")
    (repo / ".env").write_text("TOKEN=changed\n")
    assert git.out(repo, "status", "--porcelain", ".env") == "M .env"
    git.run(repo, "rm", "--quiet", "--cached", ".env")
    git.commit(repo, {".gitignore": ".env\n"}, "chore: stop tracking .env")
    assert git.out(repo, "status", "--porcelain", "--ignored", ".env") == "!! .env"


def install_hook(git: Git, remote: Path) -> None:
    hook = remote / "hooks" / "pre-receive"
    hook.write_text(f"#!/bin/sh\nexec {sys.executable} {HOOK}\n")
    hook.chmod(0o755)


def test_the_hook_refuses_a_push_that_adds_a_key_even_if_a_later_commit_removes_it(
    git: Git, workspace: Path, remote_with_clone: Callable[[str], Path]
) -> None:
    install_hook(git, workspace / "remote.git")
    alice = remote_with_clone("alice")
    leaked = git.commit(alice, {"deploy.sh": f"export KEY={FAKE_KEY}\n"}, "chore: deploy script")
    git.commit(
        alice, {"deploy.sh": "export KEY=$DEPLOY_KEY\n"}, "fix: read key from the environment"
    )
    pushed = git.run(alice, "push", "origin", "main", check=False)
    assert pushed.returncode != 0
    assert f"rejected: AWS access key ID added in {leaked[:12]} (deploy.sh)" in pushed.stderr
    assert git.out(workspace / "remote.git", "log", "--format=%s", "main") == "docs: start"


def test_the_hook_checks_new_branches_and_accepts_clean_pushes_and_deletions(
    git: Git, workspace: Path, remote_with_clone: Callable[[str], Path]
) -> None:
    install_hook(git, workspace / "remote.git")
    alice = remote_with_clone("alice")
    git.run(alice, "switch", "--quiet", "-c", "keys")
    git.commit(
        alice, {"id_ed25519": "-----BEGIN OPENSSH PRIVATE KEY-----\nAAAA\n"}, "chore: add key"
    )
    refused = git.run(alice, "push", "origin", "keys", check=False)
    assert refused.returncode != 0
    assert "rejected: private key added in" in refused.stderr
    git.run(alice, "switch", "--quiet", "-c", "clean", "main")
    git.commit(alice, {"notes.md": "no secrets\n"}, "docs: notes")
    git.run(alice, "push", "--quiet", "origin", "clean")
    git.run(alice, "push", "--quiet", "origin", "--delete", "clean")
    assert git.out(workspace / "remote.git", "branch", "--list") == "* main"


def test_the_hook_accepts_a_push_that_removes_a_key_already_on_the_remote(
    git: Git, workspace: Path, remote_with_clone: Callable[[str], Path]
) -> None:
    alice = remote_with_clone("alice")
    git.commit(alice, {"deploy.sh": f"export KEY={FAKE_KEY}\n"}, "chore: deploy script")
    git.run(alice, "push", "--quiet", "origin", "main")  # before the hook was installed
    install_hook(git, workspace / "remote.git")
    git.commit(
        alice, {"deploy.sh": "export KEY=$DEPLOY_KEY\n"}, "fix: read key from the environment"
    )
    git.run(alice, "push", "--quiet", "origin", "main")
    # The removal is accepted; the old commit still holds the key, so it must be rotated.
    remote = workspace / "remote.git"
    assert (
        git.out(remote, "log", "--format=%s", "-1", "main") == "fix: read key from the environment"
    )
    assert git.out(remote, "log", "--all", "--format=%s", "-S", FAKE_KEY).splitlines() == [
        "fix: read key from the environment",
        "chore: deploy script",
    ]
