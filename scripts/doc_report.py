#!/usr/bin/env python3
"""Report documentation measures and check example READMEs against their files.

Fails (exit 1) only on concrete errors:
- an example README runs `npm run <script>` for a script that package.json does not define;
- a path in the first column of an example README table does not exist in the example;
- a "Recommended practices" section uses a mandatory keyword (MUST, SHALL, REQUIRED);
- the technology catalog's tables disagree with a guide's front matter or the examples it links, or
  leave a guide out;
- the engineering principles page has a principle without a Kind (Rule with MUST, Heuristic with
  SHOULD) or Evidence line, or a summary table that disagrees with the principles;
- an agent adapter (CLAUDE.md, CODEX.md, .github/copilot-instructions.md) does not point to AGENTS.md
  and the README precedence, or the Copilot adapter, which some clients load without AGENTS.md,
  leaves out one of the contract's essential rules or grows past its size budget.

Reports, without failing, counts from the documentation standard:
- pages with an Evidence section, and pages that link to a tested example in examples/;
- References entries that record when they were checked or which edition or version they cite;
- pages whose next_review date has passed;
- uppercase BCP 14 keywords (MUST, SHOULD, ...) outside code.
These are measures for review, not a quality score.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import sys
from pathlib import Path

from validate_repository import ROOT, metadata_for, standard_markdown_files, without_fenced_code

SKIP_DIRS = {"node_modules", "target", "bin", "obj", "vendor", ".venv", "dist", "build", "test-results"}
BCP14 = re.compile(r"\b(MUST NOT|MUST|SHALL NOT|SHALL|SHOULD NOT|SHOULD|REQUIRED|RECOMMENDED|NOT RECOMMENDED|OPTIONAL)\b")
INLINE_CODE = re.compile(r"`[^`\n]*`")
DATED = re.compile(r"\b(checked|accessed|retrieved|reviewed)\b[^.;\n]*\b\d{4}-\d{2}-\d{2}\b", re.IGNORECASE)
VERSIONED = re.compile(r"\b(v?\d+\.\d+(\.\d+)?|RFC \d+|ISO(/IEC)? \d+|version \d+|\d{4}(-\d{2})? edition|20\d\d\.\d+)\b", re.IGNORECASE)


def _example_files(example: Path) -> list[str]:
    files = []
    for path in example.rglob("*"):
        relative = path.relative_to(example)
        if any(part in SKIP_DIRS for part in relative.parts):
            continue
        files.append(relative.as_posix() + ("/" if path.is_dir() else ""))
    return files


def _path_exists(name: str, files: list[str]) -> bool:
    """A table path may be relative to the example or to a source folder the README names,
    and a Java or C# class may be named without its extension."""
    target = name.rstrip("/")
    for file in files:
        bare = file.rstrip("/")
        if bare == target or bare.endswith("/" + target):
            return True
        stem, dot, _ = bare.rpartition(".")
        if dot and (stem == target or stem.endswith("/" + target)):
            return True
    return False


def _looks_like_path(text: str) -> bool:
    if any(char in text for char in "*… <>{}()=,") or text.startswith("-"):
        return False
    return "/" in text or re.search(r"\.[A-Za-z0-9]+$", text) is not None


def check_example_readme(readme: Path, files: list[str] | None = None) -> list[str]:
    example = readme.parent
    relative = readme.relative_to(ROOT).as_posix()
    problems = []
    full = readme.read_text(encoding="utf-8")
    package = example / "package.json"
    if package.is_file():
        scripts = json.loads(package.read_text(encoding="utf-8")).get("scripts", {})
        for match in re.finditer(r"\bnpm run ([\w:.-]+)", full):
            if match.group(1) not in scripts:
                problems.append(f"{relative}: `npm run {match.group(1)}` is not a script in package.json")
    files = _example_files(example) if files is None else files
    for line in without_fenced_code(full).splitlines():
        if not line.startswith("|") or line.startswith("| ---"):
            continue
        cells = line.split("|")
        if len(cells) < 3:
            continue
        for name in re.findall(r"`([^`]+)`", cells[1]):
            if name.split("/", 1)[0] in SKIP_DIRS:
                continue  # build output, not committed
            if _looks_like_path(name) and not _path_exists(name, files):
                problems.append(f"{relative}: `{name}` is listed but does not exist")
    return problems


def check_examples() -> list[str]:
    problems = []
    for readme in sorted((ROOT / "examples").glob("*/README.md")):
        problems.extend(check_example_readme(readme))
    return problems


def check_normative_levels(paths: list[Path]) -> list[str]:
    """A recommended practice cannot be mandatory: report MUST, SHALL or REQUIRED there."""
    problems = []
    for path in paths:
        _, body = metadata_for(path)
        prose = INLINE_CODE.sub("", without_fenced_code(section(body, "Recommended practices")))
        for keyword in re.findall(r"\b(MUST NOT|MUST|SHALL NOT|SHALL|REQUIRED)\b", prose):
            problems.append(f"{path.relative_to(ROOT).as_posix()}: '{keyword}' in Recommended practices; move the rule to Requirements")
    return problems


CATALOG = "14-technology-standards/README.md"
CATALOG_ROW = re.compile(r"^\| \[[^\]]+\]\(([^)]+\.md)\) \| ([^|]+) \| ([^|]+) \| ([^|]+) \|$")


def check_catalog() -> list[str]:
    catalog = ROOT / CATALOG
    base = catalog.parent
    problems = []
    listed: list[str] = []
    for line in without_fenced_code(catalog.read_text(encoding="utf-8")).splitlines():
        match = CATALOG_ROW.match(line)
        if match is None:
            continue
        link, status, reviewed, examples = (part.strip() for part in match.groups())
        listed.append(link)
        guide = base / link
        if not guide.is_file():
            problems.append(f"{CATALOG}: {link} does not exist")
            continue
        meta, body = metadata_for(guide)
        if status != meta.get("status"):
            problems.append(f"{CATALOG}: {link} status is {meta.get('status')}, table says {status}")
        if reviewed != meta.get("last_reviewed"):
            problems.append(f"{CATALOG}: {link} last reviewed {meta.get('last_reviewed')}, table says {reviewed}")
        linked = sorted(set(re.findall(r"\]\(\.\./\.\./examples/([^)/]+)/", without_fenced_code(body))))
        shown = sorted(set(re.findall(r"\]\(\.\./examples/([^)/]+)/", examples)))
        if linked != shown:
            problems.append(f"{CATALOG}: {link} links examples {linked or 'none'}, table shows {shown or 'none'}")
    guides = sorted(path.relative_to(base).as_posix() for path in base.rglob("*.md") if path != catalog)
    for guide in guides:
        count = listed.count(guide)
        if count != 1:
            problems.append(f"{CATALOG}: {guide} is listed {count} times")
    return problems


PRINCIPLES = "00-foundations/engineering-principles.md"
PRINCIPLES_EVIDENCE = "00-foundations/principles-evidence.md"
PRINCIPLE_HEADING = re.compile(r"^## (\d+)\. (.+)$", re.MULTILINE)
PRINCIPLE_ROW = re.compile(r"^\| (\d+) \| \[([^\]]+)\]\(#[^)]+\) \| (\w+) \|$", re.MULTILINE)
PRINCIPLE_LABELS = ("Kind", "Explanation", "Why it matters", "When it applies", "Good example",
                    "Bad example", "Common mistakes", "Agent enforcement")
KIND_LINE = re.compile(r"^\*\*Kind:\*\* (\w+)\. (.+)$", re.MULTILINE)
KIND_KEYWORD = {"Rule": re.compile(r"\bMUST\b"), "Heuristic": re.compile(r"\bSHOULD\b")}


def check_principles(relative: str = PRINCIPLES, evidence: str = PRINCIPLES_EVIDENCE) -> list[str]:
    """Each principle says whether it is a Rule (MUST) or a Heuristic (SHOULD), appears in the summary
    table under the same title and kind, and has a section with a link on the evidence page."""
    _, body = metadata_for(ROOT / relative)
    body = without_fenced_code(body)
    problems = []
    headings = [(int(number), title.strip()) for number, title in PRINCIPLE_HEADING.findall(body)]
    if not headings:
        problems.append(f"{relative}: no numbered principles")
    elif [number for number, _ in headings] != list(range(1, len(headings) + 1)):
        problems.append(f"{relative}: principles are not numbered 1 to {len(headings)} in order")
    kinds = {}
    for number, title in headings:
        text = section(body, f"{number}. {title}")
        for label in PRINCIPLE_LABELS:
            if len(re.findall(rf"^\*\*{re.escape(label)}:\*\* \S", text, flags=re.MULTILINE)) != 1:
                problems.append(f"{relative}: principle {number} needs one '{label}' line")
        match = KIND_LINE.search(text)
        if match is None:
            continue
        kind, statement = match.groups()
        kinds[number] = kind
        statement = INLINE_CODE.sub("", statement)
        if kind not in KIND_KEYWORD:
            problems.append(f"{relative}: principle {number} kind is {kind}, not Rule or Heuristic")
            continue
        other = "Heuristic" if kind == "Rule" else "Rule"
        if not KIND_KEYWORD[kind].search(statement) or KIND_KEYWORD[other].search(statement):
            word = "MUST" if kind == "Rule" else "SHOULD"
            problems.append(f"{relative}: principle {number} is a {kind}, so its statement uses {word} and only {word}")
    rows = {int(number): (title, kind) for number, title, kind in PRINCIPLE_ROW.findall(body)}
    for number, title in headings:
        if number not in rows:
            problems.append(f"{relative}: principle {number} is missing from the summary table")
        elif rows[number] != (title, kinds.get(number)):
            problems.append(f"{relative}: summary row {number} says {rows[number]}, principle says {(title, kinds.get(number))}")
    for number in sorted(set(rows) - {n for n, _ in headings}):
        problems.append(f"{relative}: summary row {number} has no principle")
    problems.extend(_check_principles_evidence(headings, evidence))
    return problems


def _check_principles_evidence(headings: list[tuple[int, str]], evidence: str) -> list[str]:
    path = ROOT / evidence
    if not path.is_file():
        return [f"{evidence}: missing; each principle needs a section there"]
    _, body = metadata_for(path)
    body = without_fenced_code(body)
    problems = []
    for number, title in headings:
        text = section(body, f"{number}. {title}")
        if not text.strip():
            problems.append(f"{evidence}: no section '{number}. {title}'")
        elif not re.search(r"^\*\*Evidence:\*\* .*\]\([^)]+\)", text, flags=re.MULTILINE):
            problems.append(f"{evidence}: principle {number} Evidence line links nothing")
    return problems


ADAPTERS = ("CLAUDE.md", "CODEX.md", ".github/copilot-instructions.md")
ADAPTER_LINKS = ("AGENTS.md", "INDEX.md")
COPILOT_ADAPTER = ".github/copilot-instructions.md"
# Rules from AGENTS.md that must reach Copilot surfaces which load only the Copilot adapter.
COPILOT_RULES = {
    "precedence": r"cannot override",
    "validator": r"python scripts/validate_repository\.py",
    "no fabrication": r"[Nn]ever fabricate",
    "conventional commits": r"Conventional Commit",
    "no push without authorization": r"push without separate authorization",
    "no secrets in examples": r"credentials",
    "report evidence": r"checks you ran",
}
COPILOT_BUDGET = 4000  # characters; keep the always-loaded file short


def check_adapters() -> list[str]:
    problems = []
    for relative in ADAPTERS:
        path = ROOT / relative
        if not path.is_file():
            problems.append(f"{relative}: missing agent adapter")
            continue
        text = path.read_text(encoding="utf-8")
        targets = {target.rsplit("/", 1)[-1] for target in re.findall(r"\]\(([^)#]+)", text)}
        for name in ADAPTER_LINKS:
            if name not in targets:
                problems.append(f"{relative}: does not link {name}")
        if "README.md" not in text or not re.search(r"(precedence|priority) hierarchy", text):
            problems.append(f"{relative}: does not point to the precedence hierarchy in README.md")
        if re.search(r"\b(may|can|should) override\b", text, flags=re.IGNORECASE):
            problems.append(f"{relative}: claims repository guidance can override higher-priority instructions")
    copilot = ROOT / COPILOT_ADAPTER
    if copilot.is_file():
        text = copilot.read_text(encoding="utf-8")
        for rule, pattern in COPILOT_RULES.items():
            if not re.search(pattern, text):
                problems.append(f"{COPILOT_ADAPTER}: missing the '{rule}' rule")
        if len(text) > COPILOT_BUDGET:
            problems.append(f"{COPILOT_ADAPTER}: {len(text)} characters, over the {COPILOT_BUDGET}-character budget")
    return problems


def section(body: str, title: str) -> str:
    match = re.search(rf"^## {re.escape(title)}\s*$(.*?)(?=^## |\Z)", body, flags=re.MULTILINE | re.DOTALL | re.IGNORECASE)
    return match.group(1) if match else ""


def page_measures(path: Path, today: dt.date) -> dict:
    meta, body = metadata_for(path)
    unfenced = without_fenced_code(body)
    prose = INLINE_CODE.sub("", unfenced)
    references = [line for line in section(body, "References").splitlines() if line.lstrip().startswith("- ")]
    try:
        overdue = dt.date.fromisoformat(meta.get("next_review", "")) < today
    except ValueError:
        overdue = False
    return {
        "evidence": bool(re.search(r"^## Evidence\s*$", unfenced, flags=re.MULTILINE)),
        "links_example": bool(re.search(r"\]\((?:\.\./)+examples/", unfenced)),
        "references": len(references),
        "dated_references": sum(1 for line in references if DATED.search(line)),
        "versioned_references": sum(1 for line in references if not DATED.search(line) and VERSIONED.search(line)),
        "bcp14": len(BCP14.findall(prose)),
        "overdue": overdue,
    }


def measures(paths: list[Path], today: dt.date) -> dict:
    pages = {path: page_measures(path, today) for path in paths}
    with_references = [m for m in pages.values() if m["references"]]
    return {
        "pages": len(pages),
        "with_evidence": sum(m["evidence"] for m in pages.values()),
        "linking_examples": sum(m["links_example"] for m in pages.values()),
        "with_references": len(with_references),
        "with_dated_reference": sum(1 for m in with_references if m["dated_references"]),
        "references": sum(m["references"] for m in pages.values()),
        "dated_references": sum(m["dated_references"] for m in pages.values()),
        "versioned_references": sum(m["versioned_references"] for m in pages.values()),
        "using_bcp14": sum(1 for m in pages.values() if m["bcp14"]),
        "overdue": sorted(path.relative_to(ROOT).as_posix() for path, m in pages.items() if m["overdue"]),
    }


def main() -> int:
    today = dt.date.today()
    result = measures(standard_markdown_files(), today)
    print(f"Documentation measures ({today.isoformat()}, {result['pages']} standards pages)")
    print(f"- Pages with an Evidence section: {result['with_evidence']} of {result['pages']};"
          f" pages linking to a tested example: {result['linking_examples']}")
    print(f"- Pages whose References include a dated entry: {result['with_dated_reference']} of {result['with_references']} with References")
    print(f"- References entries with a checked date: {result['dated_references']} of {result['references']};"
          f" with an edition or version but no date: {result['versioned_references']}")
    print(f"- Pages using uppercase BCP 14 keywords outside code: {result['using_bcp14']} of {result['pages']}")
    print(f"- Pages past next_review: {len(result['overdue'])}")
    for path in result["overdue"]:
        print(f"  - {path}")
    problems = (check_examples() + check_normative_levels(standard_markdown_files()) + check_catalog()
                + check_principles() + check_adapters())
    print("Example README, normative-level, catalog, principles and adapter checks")
    for problem in problems:
        print(f"ERROR: {problem}")
    print(f"Result: {'FAIL' if problems else 'PASS'} ({len(problems)} problem(s))")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
