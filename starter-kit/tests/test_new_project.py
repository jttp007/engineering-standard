"""Tests for starter-kit/new_project.py (standard library only, Python 3.10+)."""

from __future__ import annotations

import contextlib
import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import new_project as kit  # noqa: E402

LINK = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")
EXPECTED = {
    "AGENTS.md", "CLAUDE.md", ".github/copilot-instructions.md",
    ".github/pull_request_template.md", ".github/workflows/ci.yml",
}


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

    def generate(self, *stacks: str, standard_path: str | None = None, force: bool = False) -> tuple[int, str, str]:
        argv = [str(self.project), "--name", "Demo Shop"] + [arg for s in stacks for arg in ("--stack", s)]
        if standard_path:
            argv += ["--standard-path", standard_path]
        if force:
            argv.append("--force")
        return run(*argv)

    def written(self) -> set[str]:
        return {p.relative_to(self.project).as_posix() for p in self.project.rglob("*") if p.is_file()}

    def read(self, relative: str) -> str:
        return (self.project / relative).read_text(encoding="utf-8")

    def broken_links(self) -> list[str]:
        broken = []
        for relative in sorted(self.written()):
            if not relative.endswith(".md"):
                continue
            source = self.project / relative
            for target in LINK.findall(source.read_text(encoding="utf-8")):
                if re.match(r"^[a-z]+:", target):
                    continue
                if not (source.parent / target).exists():
                    broken.append(f"{relative}: {target}")
        return broken


class GeneratedFilesTests(Project):
    def test_only_the_project_files_are_written(self) -> None:
        code, out, _ = self.generate("react", "postgresql")
        self.assertEqual(code, 0)
        self.assertEqual(self.written(), EXPECTED)
        for maintenance in ("PROGRESS.md", "QUALITY_ASSESSMENT.md", "REVIEW_TRACKER.md", "CHANGELOG.md", "scripts", "examples"):
            self.assertNotIn(maintenance, out)
        self.assertIn("does not exist yet", out, "the user is told to add the standard")

    def test_no_placeholder_is_left_and_github_expressions_survive(self) -> None:
        self.generate("fastapi")
        for relative in EXPECTED:
            self.assertIsNone(kit.PLACEHOLDER.search(self.read(relative)), relative)
        self.assertIn("ci-${{ github.ref }}", self.read(".github/workflows/ci.yml"))
        self.assertIn("# Demo Shop: agent instructions", self.read("AGENTS.md"))

    def test_every_link_resolves_with_the_standard_as_a_submodule(self) -> None:
        self.generate("react", "fastapi", "postgresql")
        (self.project / ".standards").mkdir()
        (self.project / ".standards" / "engineering-standard").symlink_to(kit.STANDARD, target_is_directory=True)
        self.assertEqual(self.broken_links(), [])

    def test_every_link_resolves_with_a_sibling_clone(self) -> None:
        self.generate("go", "redis", standard_path="../engineering-standard")
        (self.root / "engineering-standard").symlink_to(kit.STANDARD, target_is_directory=True)
        self.assertEqual(self.broken_links(), [])
        self.assertIn("](../../engineering-standard/INDEX.md)", self.read(".github/copilot-instructions.md"))

    def test_links_are_broken_until_the_standard_is_added(self) -> None:
        self.generate("vue")
        self.assertTrue(self.broken_links())


class StackTests(Project):
    def setUp(self) -> None:
        super().setUp()
        self.catalog = kit.load_catalog()

    def test_a_stack_brings_its_area_and_its_own_pages(self) -> None:
        pages = kit.pages_for(self.catalog, ("react",))
        self.assertIn("14-technology-standards/frontend/react.md", pages)
        self.assertIn("03-frontend/frontend-baseline.md", pages)
        self.assertNotIn("04-backend/backend-baseline.md", pages)
        self.assertEqual(pages[: len(self.catalog["always"])], self.catalog["always"])

    def test_shared_pages_are_listed_once(self) -> None:
        pages = kit.pages_for(self.catalog, ("react", "vue", "nestjs"))
        self.assertEqual(len(pages), len(set(pages)))
        self.assertEqual(pages.count("14-technology-standards/languages/typescript.md"), 1)

    def test_pages_are_grouped_under_headings(self) -> None:
        headings = [heading for heading, _ in kit.page_groups(self.catalog, ("react", "fastapi", "postgresql"))]
        self.assertEqual(headings, ["Every change", "Frontend", "Backend", "Data", "React", "FastAPI", "PostgreSQL"])

    def test_every_stack_renders_and_names_existing_pages(self) -> None:
        for stack in self.catalog["stacks"]:
            with self.subTest(stack=stack):
                choice = kit.Choice("X", kit.DEFAULT_STANDARD_PATH, (stack,))
                files = kit.plan(self.project, choice)
                self.assertEqual({p.relative_to(self.project).as_posix() for p in files}, EXPECTED)

    def test_stacks_json_is_consistent(self) -> None:
        toolchains = set(kit.TOOLCHAIN_JOBS)
        for key, stack in self.catalog["stacks"].items():
            self.assertIn(stack["area"], self.catalog["areas"], key)
            self.assertIn(stack.get("toolchain"), toolchains | {None}, key)
        self.assertEqual(set(self.catalog["areas"]), set(kit.AREA_HEADINGS))


class WorkflowTests(Project):
    def jobs(self, *stacks: str) -> list[str]:
        self.generate(*stacks)
        return re.findall(r"^  ([a-z]+):$", self.read(".github/workflows/ci.yml").split("\njobs:\n", 1)[1], re.M)

    def test_jobs_follow_the_toolchains(self) -> None:
        self.assertEqual(self.jobs("react", "fastapi", "postgresql"), ["repository", "node", "python"])

    def test_a_toolchain_shared_by_two_stacks_gets_one_job(self) -> None:
        self.assertEqual(self.jobs("nextjs", "express"), ["repository", "node"])

    def test_databases_alone_get_only_the_repository_job(self) -> None:
        self.assertEqual(self.jobs("postgresql", "redis"), ["repository"])

    def test_actions_are_pinned_to_commit_shas_with_read_only_permissions(self) -> None:
        self.generate("react", "fastapi", "go", "spring-boot", "aspnet-core", "laravel")
        workflow = self.read(".github/workflows/ci.yml")
        uses = re.findall(r"uses: (\S+)", workflow)
        self.assertEqual(len(uses), 13)  # seven checkouts and six toolchain setups
        for action in uses:
            self.assertRegex(action, r"^[\w-]+/[\w-]+@[0-9a-f]{40}$")
        self.assertIn("permissions:\n  contents: read", workflow)
        self.assertEqual(workflow.count("persist-credentials: false"), 7)

    def test_the_workflow_is_valid_yaml(self) -> None:
        try:
            import yaml  # type: ignore[import-untyped]
        except ImportError:
            self.skipTest("PyYAML is not installed")
        self.generate("react", "fastapi", "go", "spring-boot", "aspnet-core", "laravel")
        parsed = yaml.safe_load(self.read(".github/workflows/ci.yml"))
        self.assertEqual(list(parsed["jobs"]), ["repository", "node", "python", "go", "java", "dotnet", "php"])
        for job in parsed["jobs"].values():
            self.assertEqual(job["runs-on"], "ubuntu-latest")
            self.assertIn("timeout-minutes", job)

    def private_key_check(self, repository: Path) -> int:
        script = kit.BASE_JOB.split("run: |\n", 1)[1]
        script = "\n".join(line[10:] for line in script.splitlines())
        return subprocess.run(["bash", "-c", script], cwd=repository, capture_output=True, check=False).returncode

    def test_the_private_key_check_fails_on_a_committed_key_only(self) -> None:
        git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.test", "-c", "commit.gpgsign=false"]
        subprocess.run(["git", "init", "-q", str(self.project)], check=True)
        (self.project / "notes.md").write_text("-----BEGIN PRIVATE KEY----- is how a key starts\n")
        (self.project / "app.py").write_text("print('hello')\n")
        subprocess.run(git + ["-C", str(self.project), "add", "."], check=True)
        self.assertEqual(self.private_key_check(self.project), 0, "documentation may mention the header")
        (self.project / "id_ed25519").write_text("-----BEGIN OPENSSH PRIVATE KEY-----\nabc\n")
        subprocess.run(git + ["-C", str(self.project), "add", "."], check=True)
        self.assertEqual(self.private_key_check(self.project), 1)


class SafetyTests(Project):
    def test_existing_files_are_not_overwritten_without_force(self) -> None:
        (self.project / "AGENTS.md").write_text("# Our own rules\n")
        code, _, err = self.generate("react")
        self.assertEqual(code, 2)
        self.assertIn("would overwrite AGENTS.md", err)
        self.assertEqual(self.written(), {"AGENTS.md"}, "nothing is written when one file would be overwritten")
        self.assertEqual(self.read("AGENTS.md"), "# Our own rules\n")
        code, _, _ = self.generate("react", force=True)
        self.assertEqual(code, 0)
        self.assertIn("# Demo Shop: agent instructions", self.read("AGENTS.md"))

    def test_unknown_or_missing_stacks_are_refused(self) -> None:
        code, _, err = self.generate("react", "cobol")
        self.assertEqual((code, "unknown stack: cobol" in err), (2, True))
        code, _, err = self.generate()
        self.assertEqual((code, "choose at least one --stack" in err), (2, True))
        self.assertEqual(self.written(), set())

    def test_the_standard_path_must_be_relative(self) -> None:
        for bad in ("/opt/engineering-standard", "C:/standards", "./standard", "a//b"):
            with self.subTest(path=bad):
                code, _, err = self.generate("react", standard_path=bad)
                self.assertEqual(code, 2)
                self.assertIn("--standard-path", err)

    def test_the_name_is_one_line(self) -> None:
        code, _, err = run(str(self.project), "--name", "Demo\n# injected", "--stack", "react")
        self.assertEqual((code, "--name" in err), (2, True))

    def test_add_submodule_needs_a_git_repository(self) -> None:
        code, _, err = run(str(self.project), "--name", "Demo", "--stack", "react", "--add-submodule", "https://example.test/x.git")
        self.assertEqual(code, 2)
        self.assertIn("not a Git repository", err)
        self.assertEqual(self.written(), set())

    def test_list_names_every_stack(self) -> None:
        code, out, _ = run("--list")
        self.assertEqual(code, 0)
        catalog = json.loads((kit.KIT / "stacks.json").read_text(encoding="utf-8"))
        self.assertEqual([line.split()[0] for line in out.splitlines()], list(catalog["stacks"]))


if __name__ == "__main__":
    unittest.main()
