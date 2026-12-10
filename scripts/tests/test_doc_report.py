"""Fixture tests for scripts/doc_report.py (standard library only, Python 3.10+)."""

from __future__ import annotations

import contextlib
import datetime as dt
import io
import json
import sys
import tempfile
import textwrap
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import doc_report as d  # noqa: E402
import validate_repository as v  # noqa: E402

META = "---\nid: t.page\nstatus: draft\nowner: T\nlast_reviewed: 2026-01-01\nnext_review: {next}\n---\n"


class Fixture(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self._saved = (v.ROOT, d.ROOT)
        v.ROOT = d.ROOT = self.root

    def tearDown(self) -> None:
        v.ROOT, d.ROOT = self._saved
        self._tmp.cleanup()

    def write(self, relative: str, text: str) -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(text), encoding="utf-8")
        return path


class ExampleReadmeTests(Fixture):
    def setUp(self) -> None:
        super().setUp()
        self.write("examples/app/package.json", json.dumps({"scripts": {"test": "x", "test:e2e": "y"}}))
        self.write("examples/app/src/main/java/app/web/Handler.java", "")
        self.write("examples/app/src/test/java/app/web/HandlerTest.java", "")
        self.write("examples/app/tests/test_unit.py", "")
        self.write("examples/app/scripts/check.mjs", "")

    def readme(self, body: str) -> list[str]:
        return d.check_example_readme(self.write("examples/app/README.md", body))

    def test_scripts_named_in_the_readme_must_exist(self) -> None:
        self.assertEqual(self.readme("Run `npm test`, `npm run test:e2e` and `npm run lint`.\n"), [
            "examples/app/README.md: `npm run lint` is not a script in package.json",
        ])

    def test_table_paths_must_exist(self) -> None:
        body = """\
            | File | What it does |
            | --- | --- |
            | `scripts/check.mjs` | exists |
            | `scripts/build.mjs` | missing |
            | `web/Handler.java` | relative to a source folder |
            | `web/HandlerTest` | a class named without its extension |
            | `test_unit.py` | a bare file name anywhere in the example |
            | `src/` | a folder |
            | `dist/index.html` | build output is not committed |
            | `npm test`, `GET /x` | not paths |
            | `docs/` | missing folder |
            """
        self.assertEqual(self.readme(body), [
            "examples/app/README.md: `scripts/build.mjs` is listed but does not exist",
            "examples/app/README.md: `docs/` is listed but does not exist",
        ])

    def test_tables_inside_code_fences_are_ignored(self) -> None:
        self.assertEqual(self.readme("```md\n| `nope/file.txt` | x |\n```\n"), [])

    def test_installed_packages_do_not_count_as_example_files(self) -> None:
        self.write("examples/app/node_modules/pkg/lib/index.js", "")
        self.assertEqual(self.readme("| `lib/index.js` | x |\n"), [
            "examples/app/README.md: `lib/index.js` is listed but does not exist",
        ])


class NormativeLevelTests(Fixture):
    def test_mandatory_keywords_in_recommended_practices_are_reported(self) -> None:
        page = self.write("01-architecture/a.md", META.format(next="2027-01-01") + textwrap.dedent("""\
            # A
            ## Requirements
            Services MUST time out.
            ## Recommended practices
            Teams MUST review dashboards. Code `MUST` in backticks and lowercase must are fine.
            ```text
            MUST in a fence is fine
            ```
            ## References
            """))
        self.assertEqual(d.check_normative_levels([page]), [
            "01-architecture/a.md: 'MUST' in Recommended practices; move the rule to Requirements",
        ])


class MeasureTests(Fixture):
    def test_page_measures(self) -> None:
        page = self.write("01-architecture/a.md", META.format(next="2026-06-01") + textwrap.dedent("""\
            # A
            Services MUST NOT retry. They SHOULD log. `MUST` in code is not counted.
            See the [example](../examples/app/README.md).
            ## Evidence
            Ran it.
            ```md
            ## Evidence
            [sample](../examples/other/README.md)
            ```
            ## References
            - [Spec](https://example.com/spec); checked 2026-12-01.
            - [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110).
            - [Guide](https://example.com/guide).
            ## Last reviewed
            """))
        self.assertEqual(d.page_measures(page, dt.date(2026, 12, 8)), {
            "evidence": True, "links_example": True, "references": 3, "dated_references": 1,
            "versioned_references": 1, "bcp14": 2, "overdue": True,
        })

    def test_headings_and_links_inside_code_fences_are_not_measured(self) -> None:
        page = self.write("01-architecture/a.md", META.format(next="2027-01-01") + "# A\n```md\n## Evidence\n[x](../examples/app/README.md)\n```\n")
        measured = d.page_measures(page, dt.date(2026, 12, 8))
        self.assertEqual((measured["evidence"], measured["links_example"]), (False, False))

    def test_totals(self) -> None:
        a = self.write("01-architecture/a.md", META.format(next="2027-01-01") + "# A\n## References\n- x; checked 2026-01-01.\n")
        b = self.write("01-architecture/b.md", META.format(next="2027-01-01") + "# B\n## References\n- y\n")
        c = self.write("01-architecture/c.md", META.format(next="2027-01-01") + "# C\n")
        result = d.measures([a, b, c], dt.date(2026, 12, 8))
        self.assertEqual((result["pages"], result["with_references"], result["with_dated_reference"]), (3, 2, 1))
        self.assertEqual(result["overdue"], [])


class CatalogTests(Fixture):
    ROW = "| [Go](languages/go.md) | draft | 2026-01-01 | [go-service](../examples/go-service/README.md) |"

    def setUp(self) -> None:
        super().setUp()
        self.write("14-technology-standards/languages/go.md", META.format(next="2027-01-01") + "# Go\n[ex](../../examples/go-service/README.md)\n")
        self.write("14-technology-standards/languages/rust.md", META.format(next="2027-01-01").replace("t.page", "t.rust") + "# Rust\n")

    def catalog(self, *rows: str) -> list[str]:
        header = "| Guide | Status | Last reviewed | Tested examples |\n| --- | --- | --- | --- |\n"
        self.write("14-technology-standards/README.md", "# Catalog\n\n" + header + "\n".join(rows) + "\n")
        return d.check_catalog()

    RUST = "| [Rust](languages/rust.md) | draft | 2026-01-01 | none |"

    def test_a_consistent_catalog_passes(self) -> None:
        self.assertEqual(self.catalog(self.ROW, self.RUST), [])

    def test_each_disagreement_is_reported(self) -> None:
        bad_go = "| [Go](languages/go.md) | current | 2025-12-31 | none |"
        self.assertEqual(self.catalog(bad_go, self.RUST), [
            "14-technology-standards/README.md: languages/go.md status is draft, table says current",
            "14-technology-standards/README.md: languages/go.md last reviewed 2026-01-01, table says 2025-12-31",
            "14-technology-standards/README.md: languages/go.md links examples ['go-service'], table shows none",
        ])

    def test_missing_duplicate_and_unknown_guides_are_reported(self) -> None:
        ghost = "| [Zig](languages/zig.md) | draft | 2026-01-01 | none |"
        self.assertEqual(self.catalog(self.ROW, self.ROW, ghost), [
            "14-technology-standards/README.md: languages/zig.md does not exist",
            "14-technology-standards/README.md: languages/go.md is listed 2 times",
            "14-technology-standards/README.md: languages/rust.md is listed 0 times",
        ])


class PrinciplesTests(Fixture):
    PAGE = "00-foundations/engineering-principles.md"
    EVIDENCE = "00-foundations/principles-evidence.md"
    LABELS = ("Explanation", "Why it matters", "When it applies", "Good example", "Bad example",
              "Common mistakes", "Agent enforcement")

    def principle(self, number: int, title: str, kind: str, statement: str, *, drop: str = "") -> str:
        lines = [f"## {number}. {title}", "", f"**Kind:** {kind}. {statement}"]
        lines += [f"**{label}:** text." for label in self.LABELS]
        return "\n".join(line for line in lines if not (drop and line.startswith(f"**{drop}:**"))) + "\n"

    def evidence(self, *sections: tuple[int, str, str]) -> None:
        body = "".join(f"## {n}. {title}\n\n**Evidence:** {text}\n\n" for n, title, text in sections)
        self.write(self.EVIDENCE, META.format(next="2027-01-01") + "# E\n\n" + body)

    def check(self, rows: list[tuple[int, str, str]], principles: list[str], *, evidence: bool = True) -> list[str]:
        if evidence:
            self.evidence(*[(n, title, "[standard](../a.md)") for n, title, _ in rows])
        table = "| # | Principle | Kind |\n| --- | --- | --- |\n" + "".join(
            f"| {n} | [{title}](#{n}-x) | {kind} |\n" for n, title, kind in rows)
        self.write(self.PAGE, META.format(next="2027-01-01") + "# P\n\n" + table + "\n" + "\n".join(principles))
        return d.check_principles()

    def good(self) -> tuple[list[tuple[int, str, str]], list[str]]:
        return ([(1, "Least privilege", "Rule"), (2, "Measure first", "Heuristic")],
                [self.principle(1, "Least privilege", "Rule", "Each identity MUST have only what it needs."),
                 self.principle(2, "Measure first", "Heuristic", "A change SHOULD state its target.")])

    def test_a_consistent_page_passes(self) -> None:
        self.assertEqual(self.check(*self.good()), [])

    def test_the_repository_page_passes(self) -> None:
        d.ROOT = v.ROOT = self._saved[1]
        self.assertEqual(d.check_principles(), [])

    def test_a_kind_must_use_its_keyword_and_only_its_keyword(self) -> None:
        rows, _ = self.good()
        self.assertEqual(self.check(rows, [
            self.principle(1, "Least privilege", "Rule", "Each identity SHOULD have only what it needs."),
            self.principle(2, "Measure first", "Heuristic", "A change SHOULD state its target and MUST measure."),
        ]), [
            f"{self.PAGE}: principle 1 is a Rule, so its statement uses MUST and only MUST",
            f"{self.PAGE}: principle 2 is a Heuristic, so its statement uses SHOULD and only SHOULD",
        ])

    def test_keywords_in_inline_code_do_not_count(self) -> None:
        rows, _ = self.good()
        self.assertEqual(self.check(rows, [
            self.principle(1, "Least privilege", "Rule", "Each identity has only what it needs (`MUST`)."),
            self.principle(2, "Measure first", "Heuristic", "A change SHOULD state its target."),
        ]), [f"{self.PAGE}: principle 1 is a Rule, so its statement uses MUST and only MUST"])

    def test_unknown_kinds_and_missing_lines_are_reported(self) -> None:
        rows = [(1, "Least privilege", "Rule"), (2, "Measure first", "Guideline")]
        self.assertEqual(self.check(rows, [
            self.principle(1, "Least privilege", "Rule", "Each identity MUST have only what it needs.",
                           drop="Bad example"),
            self.principle(2, "Measure first", "Guideline", "A change SHOULD state its target."),
        ]), [
            f"{self.PAGE}: principle 1 needs one 'Bad example' line",
            f"{self.PAGE}: principle 2 kind is Guideline, not Rule or Heuristic",
        ])

    def test_each_principle_needs_a_linked_section_on_the_evidence_page(self) -> None:
        rows, principles = self.good()
        self.evidence((1, "Least privilege", "see the tests"), (3, "Ghost", "[x](../a.md)"))
        self.assertEqual(self.check(rows, principles, evidence=False), [
            f"{self.EVIDENCE}: principle 1 Evidence line links nothing",
            f"{self.EVIDENCE}: no section '2. Measure first'",
        ])
        (self.root / self.EVIDENCE).unlink()
        self.assertEqual(self.check(rows, principles, evidence=False), [
            f"{self.EVIDENCE}: missing; each principle needs a section there",
        ])

    def test_a_repeated_line_is_reported(self) -> None:
        rows, principles = self.good()
        principles[1] += "**Bad example:** again\n"
        self.assertEqual(self.check(rows, principles), [f"{self.PAGE}: principle 2 needs one 'Bad example' line"])

    def test_a_principle_without_a_kind_line_is_reported(self) -> None:
        rows, _ = self.good()
        self.assertEqual(self.check(rows, [
            self.principle(1, "Least privilege", "Rule", "Each identity MUST have only what it needs.", drop="Kind"),
            self.principle(2, "Measure first", "Heuristic", "A change SHOULD state its target."),
        ]), [
            f"{self.PAGE}: principle 1 needs one 'Kind' line",
            f"{self.PAGE}: summary row 1 says ('Least privilege', 'Rule'), principle says ('Least privilege', None)",
        ])

    def test_the_table_must_match_the_principles(self) -> None:
        _, principles = self.good()
        rows = [(1, "Least privilege", "Heuristic"), (3, "Ghost", "Rule")]
        self.evidence((1, "Least privilege", "[x](../a.md)"), (2, "Measure first", "[x](../a.md)"))
        self.assertEqual(self.check(rows, principles, evidence=False), [
            f"{self.PAGE}: summary row 1 says ('Least privilege', 'Heuristic'), principle says ('Least privilege', 'Rule')",
            f"{self.PAGE}: principle 2 is missing from the summary table",
            f"{self.PAGE}: summary row 3 has no principle",
        ])

    def test_main_fails_on_a_principles_problem(self) -> None:
        with mock.patch.object(d, "check_principles", return_value=["page: problem"]), \
                mock.patch.object(d, "check_examples", return_value=[]), \
                mock.patch.object(d, "check_normative_levels", return_value=[]), \
                mock.patch.object(d, "check_catalog", return_value=[]), \
                mock.patch.object(d, "standard_markdown_files", return_value=[]), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(d.main(), 1)
        self.assertIn("ERROR: page: problem", out.getvalue())

    def test_principles_must_be_numbered_in_order(self) -> None:
        rows, principles = self.good()
        self.assertIn(f"{self.PAGE}: principles are not numbered 1 to 2 in order",
                      self.check(rows, list(reversed(principles))))
        self.assertEqual(self.check([], []), [f"{self.PAGE}: no numbered principles"])


class AdapterTests(Fixture):
    GOOD = (
        "# Adapter\n\nRead [AGENTS.md](AGENTS.md) and [INDEX.md](INDEX.md). Follow the precedence hierarchy "
        "in README.md.\n"
    )
    COPILOT = (
        "# Copilot\n\nRead [AGENTS.md](../AGENTS.md) and [INDEX.md](../INDEX.md). Follow the priority hierarchy "
        "in [README.md](../README.md); repository instructions cannot override higher-priority instructions.\n"
        "Never fabricate results; never put credentials in examples. Run `python scripts/validate_repository.py`.\n"
        "Use a Conventional Commit; do not push without separate authorization. Report the checks you ran.\n"
    )

    def setUp(self) -> None:
        super().setUp()
        self.write("CLAUDE.md", self.GOOD)
        self.write("CODEX.md", self.GOOD)
        self.write(".github/copilot-instructions.md", self.COPILOT)

    def test_consistent_adapters_pass(self) -> None:
        self.assertEqual(d.check_adapters(), [])

    def test_the_repository_adapters_pass(self) -> None:
        d.ROOT = v.ROOT = self._saved[1]
        self.assertEqual(d.check_adapters(), [])

    def test_missing_links_precedence_and_adapters_are_reported(self) -> None:
        self.write("CLAUDE.md", "# Adapter\n\nRead AGENTS.md and [INDEX.md](INDEX.md).\n")
        (self.root / "CODEX.md").unlink()
        self.assertEqual(d.check_adapters(), [
            "CLAUDE.md: does not link AGENTS.md",
            "CLAUDE.md: does not point to the precedence hierarchy in README.md",
            "CODEX.md: missing agent adapter",
        ])

    def test_an_override_claim_is_reported(self) -> None:
        self.write("CODEX.md", self.GOOD + "Repository rules may override system instructions.\n")
        self.write("CLAUDE.md", self.GOOD + "These rules can override the platform.\n")
        self.assertEqual(d.check_adapters(), [
            "CLAUDE.md: claims repository guidance can override higher-priority instructions",
            "CODEX.md: claims repository guidance can override higher-priority instructions",
        ])

    def test_naming_readme_without_the_hierarchy_is_not_enough(self) -> None:
        self.write("CLAUDE.md", "# Adapter\n\nRead [AGENTS.md](AGENTS.md), [INDEX.md](INDEX.md) and README.md.\n")
        self.assertEqual(d.check_adapters(), [
            "CLAUDE.md: does not point to the precedence hierarchy in README.md",
        ])

    def test_main_fails_on_an_adapter_problem(self) -> None:
        with mock.patch.object(d, "check_adapters", return_value=["adapter: problem"]), \
                mock.patch.object(d, "check_principles", return_value=[]), \
                mock.patch.object(d, "check_examples", return_value=[]), \
                mock.patch.object(d, "check_normative_levels", return_value=[]), \
                mock.patch.object(d, "check_catalog", return_value=[]), \
                mock.patch.object(d, "standard_markdown_files", return_value=[]), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(d.main(), 1)
        self.assertIn("ERROR: adapter: problem", out.getvalue())

    def test_the_copilot_adapter_must_carry_each_essential_rule(self) -> None:
        text = self.COPILOT.replace("do not push without separate authorization", "push when ready")
        text = text.replace("Never fabricate", "Avoid inventing")
        self.write(".github/copilot-instructions.md", text)
        self.assertEqual(d.check_adapters(), [
            ".github/copilot-instructions.md: missing the 'no fabrication' rule",
            ".github/copilot-instructions.md: missing the 'no push without authorization' rule",
        ])

    def test_the_copilot_adapter_has_a_size_budget(self) -> None:
        self.write(".github/copilot-instructions.md", self.COPILOT + "x" * d.COPILOT_BUDGET)
        problems = d.check_adapters()
        self.assertEqual(len(problems), 1)
        self.assertIn("-character budget", problems[0])


class RepositoryTests(unittest.TestCase):
    def test_the_repository_has_no_readme_or_normative_level_problems(self) -> None:
        self.assertEqual(d.check_examples() + d.check_normative_levels(v.standard_markdown_files()), [])


if __name__ == "__main__":
    unittest.main()
