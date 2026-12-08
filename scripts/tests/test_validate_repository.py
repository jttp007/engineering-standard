"""Fixture tests for scripts/validate_repository.py (standard library only, Python 3.10+).

Run from the repository root: python -m unittest discover -s scripts/tests
Each test writes small Markdown files into a temporary directory and points the validator at it.
Tests named "test_limit_..." pin down known parser limits that the validation page documents.
"""

from __future__ import annotations

import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import validate_repository as v  # noqa: E402

GOOD_META = """\
---
id: test.page
status: draft
owner: Test Maintainer
last_reviewed: 2026-01-01
next_review: 2026-07-01
---
"""


class FixtureCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self._saved_root = v.ROOT
        v.ROOT = self.root

    def tearDown(self) -> None:
        v.ROOT = self._saved_root
        self._tmp.cleanup()

    def write(self, relative: str, text: str) -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(text), encoding="utf-8")
        return path


class MetadataTests(FixtureCase):
    def test_a_complete_page_passes(self) -> None:
        page = self.write("00-foundations/a.md", GOOD_META + "# Title\n")
        self.assertEqual(v.check_metadata([page]), [])

    def test_each_missing_field_is_reported(self) -> None:
        page = self.write("00-foundations/a.md", "---\nid: test.page\nstatus: draft\n---\n# Title\n")
        errors = v.check_metadata([page])
        for field in ("owner", "last_reviewed", "next_review"):
            self.assertIn(f"00-foundations/a.md: missing metadata field '{field}'", errors)

    def test_missing_front_matter_is_reported(self) -> None:
        page = self.write("00-foundations/a.md", "# Title\n")
        self.assertEqual(v.check_metadata([page]), ["00-foundations/a.md: missing YAML front matter"])

    def test_invalid_and_duplicate_ids(self) -> None:
        a = self.write("00-foundations/a.md", GOOD_META + "# A\n")
        b = self.write("00-foundations/b.md", GOOD_META + "# B\n")
        c = self.write("00-foundations/c.md", GOOD_META.replace("test.page", "Test_Page") + "# C\n")
        errors = v.check_metadata([a, b, c])
        self.assertIn("00-foundations/b.md: duplicate id 'test.page' also used by 00-foundations/a.md", errors)
        self.assertIn("00-foundations/c.md: invalid document id 'Test_Page'", errors)

    def test_status_dates_and_owner_rules(self) -> None:
        bad = GOOD_META.replace("status: draft", "status: approved").replace(
            "next_review: 2026-07-01", "next_review: 2025-12-31").replace("Test Maintainer", "TBD")
        page = self.write("00-foundations/a.md", bad + "# Title\n")
        errors = v.check_metadata([page])
        self.assertIn("00-foundations/a.md: status must be one of current, deprecated, draft, retired", errors)
        self.assertIn("00-foundations/a.md: next_review precedes last_reviewed", errors)
        self.assertIn("00-foundations/a.md: owner must be an accountable role, not a placeholder", errors)

    def test_non_iso_and_future_dates(self) -> None:
        page = self.write("00-foundations/a.md", GOOD_META.replace("2026-01-01", "01/01/2026") + "# Title\n")
        self.assertIn("00-foundations/a.md: last_reviewed must be an ISO date (YYYY-MM-DD)", v.check_metadata([page]))
        future = self.write("00-foundations/b.md", GOOD_META.replace("id: test.page", "id: test.b").replace(
            "last_reviewed: 2026-01-01", "last_reviewed: 2999-01-01").replace("next_review: 2026-07-01", "next_review: 2999-07-01") + "# B\n")
        self.assertIn("00-foundations/b.md: last_reviewed is in the future", v.check_metadata([future]))

    def test_a_title_inside_a_code_fence_does_not_count(self) -> None:
        page = self.write("00-foundations/a.md", GOOD_META + "```bash\n# not a title\n```\n")
        self.assertEqual(v.check_metadata([page]), ["00-foundations/a.md: missing level-one title"])

    def test_template_sections(self) -> None:
        meta = GOOD_META.replace("test.page", "template.pull-request")
        page = self.write("17-templates/pr.md", meta + "# PR\n\n## Summary\n\n```md\n## Verification evidence\n```\n")
        self.assertEqual(
            v.check_metadata([page]),
            ["17-templates/pr.md: required template section missing: Verification evidence"],
        )

    def test_crlf_line_endings_are_accepted(self) -> None:
        # read_text() translates CRLF to LF, so a file saved on Windows parses the same way.
        page = self.root / "00-foundations/a.md"
        page.parent.mkdir(parents=True)
        page.write_bytes((GOOD_META + "# Title\n").replace("\n", "\r\n").encode())
        self.assertEqual(v.check_metadata([page]), [])

    def test_limit_inline_yaml_comments_are_part_of_the_value(self) -> None:
        page = self.write("00-foundations/a.md", GOOD_META.replace("status: draft", "status: draft # pending review") + "# T\n")
        self.assertIn("00-foundations/a.md: status must be one of current, deprecated, draft, retired", v.check_metadata([page]))


class SectionTests(FixtureCase):
    def test_required_sections_ignore_headings_in_code(self) -> None:
        self.write("01-architecture/a.md", GOOD_META + textwrap.dedent("""\
            # Page

            ```bash
            # Objective
            ```

            ## References

            ## Last reviewed
            """))
        errors = v.check_required_sections()
        self.assertEqual(errors, ["01-architecture/a.md: required section missing: objective"])


class AnchorTests(FixtureCase):
    def test_slugs_follow_the_github_rules_used_by_the_repository(self) -> None:
        page = self.write("a.md", textwrap.dedent("""\
            # Rendering and performance
            ## A & B
            ## `code` and [a link](x.md)
            ## Repeat
            ## Repeat
            ## snake_case stays
            ## Ünïcode letters
            ```md
            ## Inside a fence
            ```
            """))
        self.assertEqual(v.anchors_for(page), {
            "rendering-and-performance", "a--b", "code-and-a-link", "repeat", "repeat-1",
            "snake_case-stays", "ünïcode-letters",
        })


class LinkTests(FixtureCase):
    def test_good_links_pass(self) -> None:
        self.write("docs/target.md", "# Target\n\n## Section two\n")
        self.write("docs/folder/README.md", "# Folder\n")
        source = self.write("docs/source.md", textwrap.dedent("""\
            [same](target.md), [anchor](target.md#section-two), [folder](folder/),
            [local](#local), [titled](target.md "Title"), [web](https://example.com/x),
            [mail](mailto:a@example.com), ![image](missing.png)
            ## Local
            """))
        self.assertEqual(v.check_links([source]), [])

    def test_broken_targets_anchors_and_folders_are_reported(self) -> None:
        self.write("docs/target.md", "# Target\n")
        (self.root / "docs/empty").mkdir(parents=True)
        source = self.write("docs/source.md", "[a](nope.md) [b](target.md#missing) [c](empty/) [d](#gone)\n")
        self.assertEqual(v.check_links([source]), [
            "docs/source.md: broken internal link: nope.md",
            "docs/source.md: missing anchor 'missing' in docs/target.md",
            "docs/source.md: link target directory has no index: empty/",
            "docs/source.md: missing anchor 'gone' in docs/source.md",
        ])

    def test_links_inside_code_fences_are_not_checked(self) -> None:
        source = self.write("docs/source.md", "```md\n[example](does-not-exist.md)\n```\n~~~\n[x](y.md)\n~~~\n")
        self.assertEqual(v.check_links([source]), [])

    def test_a_longer_fence_is_only_closed_by_a_fence_at_least_as_long(self) -> None:
        source = self.write("docs/source.md", "````md\n```\n[inner](nope.md)\n```\n````\n[after](nope.md)\n")
        self.assertEqual(v.check_links([source]), ["docs/source.md: broken internal link: nope.md"])

    def test_a_backtick_fence_is_not_closed_by_tildes(self) -> None:
        source = self.write("docs/source.md", "```md\n~~~\n[inner](nope.md)\n```\n[after](gone.md)\n")
        self.assertEqual(v.check_links([source]), ["docs/source.md: broken internal link: gone.md"])

    def test_fragments_match_anchors_without_regard_to_case(self) -> None:
        # GitHub generates lowercase ids; the validator accepts a fragment written in another case.
        self.write("docs/target.md", "# Target\n\n## Section Two\n")
        source = self.write("docs/source.md", "[a](target.md#Section-Two)\n")
        self.assertEqual(v.check_links([source]), [])

    def test_limit_reference_style_links_are_not_checked(self) -> None:
        source = self.write("docs/source.md", "[text][ref]\n\n[ref]: nope.md\n")
        self.assertEqual(v.check_links([source]), [])

    def test_limit_links_in_inline_code_are_checked(self) -> None:
        source = self.write("docs/source.md", "Write `[text](nope.md)` like this.\n")
        self.assertEqual(v.check_links([source]), ["docs/source.md: broken internal link: nope.md"])


class ReferenceAndTermTests(FixtureCase):
    def test_terminology_and_malformed_urls(self) -> None:
        source = self.write("docs/a.md", "Use Github and Javascript. See https://[bad and https://ok.example/x.\n")
        errors = v.check_references_and_terminology([source])
        self.assertIn("docs/a.md: use canonical technology term 'GitHub'", errors)
        self.assertIn("docs/a.md: use canonical technology term 'JavaScript'", errors)
        self.assertIn("docs/a.md: malformed external reference: https://[bad", errors)
        self.assertEqual(len(errors), 3)


class StructureTests(FixtureCase):
    def test_every_missing_required_path_is_reported(self) -> None:
        errors = v.check_structure()
        self.assertIn("missing required root file: AGENTS.md", errors)
        self.assertIn("missing required directory: 03-frontend", errors)
        self.assertIn("missing required standard: 00-foundations/engineering-principles.md", errors)
        self.assertIn("missing validation script: scripts/check_links.py", errors)
        self.assertTrue(any(e.startswith("missing required reference example asset: examples/") for e in errors))

    def test_required_example_files_exist_and_are_unique(self) -> None:
        self.assertEqual(len(v.REQUIRED_EXAMPLE_FILES), len(set(v.REQUIRED_EXAMPLE_FILES)))


class ReportTests(unittest.TestCase):
    def test_report_returns_nonzero_on_errors(self) -> None:
        import contextlib
        import io

        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(v.report("T", ["x"]), 1)
            self.assertEqual(v.report("T", []), 0)
        self.assertIn("Result: FAIL (1 issue(s))", out.getvalue())


class RepositoryTests(unittest.TestCase):
    def test_the_repository_itself_passes(self) -> None:
        paths = v.standard_markdown_files()
        self.assertGreater(len(paths), 100)
        self.assertEqual(v.check_structure() + v.check_metadata(paths) + v.check_required_sections(), [])


if __name__ == "__main__":
    unittest.main()
