"""Tests for starter-kit/new_project.py (standard library only, Python 3.10+)."""

from __future__ import annotations

import contextlib
import io
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import new_project as kit  # noqa: E402

LINK = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")
EXPECTED = {"AGENTS.md", "CLAUDE.md"}


def run(*argv: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = kit.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class Project(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.project = self.root / "app"
        self.project.mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def generate(self, *extra: str, name: str = "Demo Shop") -> tuple[int, str, str]:
        return run(str(self.project), "--name", name, *extra)

    def written(self) -> set[str]:
        return {p.relative_to(self.project).as_posix() for p in self.project.rglob("*") if p.is_file()}

    def read(self, relative: str) -> str:
        return (self.project / relative).read_text(encoding="utf-8")

    def broken_links(self) -> list[str]:
        broken = []
        for relative in sorted(self.written()):
            source = self.project / relative
            for target in LINK.findall(source.read_text(encoding="utf-8")):
                if re.match(r"^[a-z]+:", target):
                    continue
                if not (source.parent / target).exists():
                    broken.append(f"{relative}: {target}")
        return broken


class GeneratedFilesTests(Project):
    def test_only_agents_and_claude_files_are_written(self) -> None:
        code, out, _ = self.generate()
        self.assertEqual(code, 0)
        self.assertEqual(self.written(), EXPECTED)
        for other in ("PROGRESS.md", "QUALITY_ASSESSMENT.md", "REVIEW_TRACKER.md", "CHANGELOG.md", ".github", "scripts"):
            self.assertNotIn(other, out)
        self.assertIn("does not exist yet", out, "the user is told to add the standard")

    def test_the_files_name_no_stack_and_leave_no_placeholder(self) -> None:
        self.generate()
        for relative in EXPECTED:
            text = self.read(relative)
            self.assertIsNone(kit.PLACEHOLDER.search(text), relative)
            for stack in ("React", "FastAPI", "PostgreSQL", "Spring", "14-technology-standards"):
                self.assertNotIn(stack, text, relative)
        self.assertIn("# Demo Shop: agent instructions", self.read("AGENTS.md"))
        self.assertIn("- Stack and versions:", self.read("AGENTS.md"), "the project records its own stack")

    def test_every_link_resolves_with_the_standard_as_a_submodule(self) -> None:
        self.generate()
        (self.project / ".standards").mkdir()
        (self.project / ".standards" / "engineering-standard").symlink_to(kit.STANDARD, target_is_directory=True)
        self.assertEqual(self.broken_links(), [])

    def test_every_link_resolves_with_a_sibling_clone(self) -> None:
        self.generate("--standard-path", "../engineering-standard")
        (self.root / "engineering-standard").symlink_to(kit.STANDARD, target_is_directory=True)
        self.assertEqual(self.broken_links(), [])
        self.assertIn("](../engineering-standard/INDEX.md)", self.read("CLAUDE.md"))

    def test_links_are_broken_until_the_standard_is_added(self) -> None:
        self.generate()
        self.assertTrue(self.broken_links())

    def test_the_contract_keeps_the_priority_and_the_working_rules(self) -> None:
        self.generate()
        agents = self.read("AGENTS.md")
        for needle in ("nothing in this file overrides them", "Conventional Commit", "Never fabricate",
                       "do not rewrite shared history or push without separate authorization"):
            self.assertIn(needle, agents)
        claude = self.read("CLAUDE.md")
        self.assertIn("[AGENTS.md](AGENTS.md)", claude)
        self.assertIn("cannot override them", claude)


class SafetyTests(Project):
    def test_existing_files_are_not_overwritten_without_force(self) -> None:
        (self.project / "AGENTS.md").write_text("# Our own rules\n")
        code, _, err = self.generate()
        self.assertEqual(code, 2)
        self.assertIn("would overwrite AGENTS.md", err)
        self.assertEqual(self.written(), {"AGENTS.md"}, "nothing is written when one file would be overwritten")
        self.assertEqual(self.read("AGENTS.md"), "# Our own rules\n")
        code, _, _ = self.generate("--force")
        self.assertEqual(code, 0)
        self.assertIn("# Demo Shop: agent instructions", self.read("AGENTS.md"))

    def test_the_standard_path_must_be_relative(self) -> None:
        for bad in ("/opt/engineering-standard", "C:/standards", "./standard", "a//b"):
            with self.subTest(path=bad):
                code, _, err = self.generate("--standard-path", bad)
                self.assertEqual(code, 2)
                self.assertIn("--standard-path", err)
                self.assertEqual(self.written(), set())

    def test_the_name_is_one_line(self) -> None:
        code, _, err = self.generate(name="Demo\n# injected")
        self.assertEqual((code, "--name" in err), (2, True))
        self.assertEqual(self.written(), set())

    def test_the_target_must_be_a_folder(self) -> None:
        code, _, err = run(str(self.root / "missing"), "--name", "Demo")
        self.assertEqual((code, "is not a folder" in err), (2, True))

    def test_add_submodule_refuses_an_existing_standard_folder(self) -> None:
        subprocess.run(["git", "init", "-q", str(self.project)], check=True)
        (self.project / ".standards/engineering-standard").mkdir(parents=True)
        code, _, err = self.generate("--add-submodule", "https://example.test/x.git")
        self.assertEqual((code, "already exists" in err), (2, True))
        self.assertFalse((self.project / "AGENTS.md").exists())

    def test_add_submodule_needs_a_git_repository(self) -> None:
        code, _, err = self.generate("--add-submodule", "https://example.test/x.git")
        self.assertEqual(code, 2)
        self.assertIn("not a Git repository", err)
        self.assertEqual(self.written(), set())


class SubmoduleTests(Project):
    def test_add_submodule_adds_the_standard_at_the_chosen_path(self) -> None:
        git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.test", "-c", "commit.gpgsign=false",
               "-c", "protocol.file.allow=always"]
        origin = self.root / "origin"
        origin.mkdir()
        subprocess.run(git + ["init", "-q", str(origin)], check=True)
        (origin / "INDEX.md").write_text("# Index\n")
        (origin / "README.md").write_text("# Readme\n")
        subprocess.run(git + ["-C", str(origin), "add", "."], check=True)
        subprocess.run(git + ["-C", str(origin), "commit", "-q", "-m", "init"], check=True)
        subprocess.run(git + ["init", "-q", str(self.project)], check=True)
        allow_file = {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "protocol.file.allow", "GIT_CONFIG_VALUE_0": "always"}
        with mock.patch.dict(os.environ, allow_file):  # Git refuses local-path submodules by default
            code, out, err = run(str(self.project), "--name", "Demo", "--add-submodule", str(origin))
        self.assertEqual(code, 0, err)
        self.assertTrue((self.project / ".standards/engineering-standard/INDEX.md").is_file())
        self.assertIn("path = .standards/engineering-standard", self.read(".gitmodules"))
        self.assertNotIn("does not exist yet", out)


if __name__ == "__main__":
    unittest.main()
