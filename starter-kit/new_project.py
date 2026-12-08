#!/usr/bin/env python3
"""Set up a new project to follow The Engineering Standard.

Writes AGENTS.md, CLAUDE.md, .github/copilot-instructions.md, a pull request template and a CI
workflow into the target project. The agent files link to the standard's pages for the chosen
stack, through the path where the project keeps the standard (a Git submodule or a sibling
clone). None of the standard's own maintenance files (trackers, validators, examples) is copied.

Examples:
  python starter-kit/new_project.py ../my-app --name "My App" --stack react --stack postgresql
  python starter-kit/new_project.py ../my-app --name "My App" --stack fastapi \\
      --standard-path ../engineering-standard          # a sibling clone instead of a submodule
  python starter-kit/new_project.py --list

Standard library only; Python 3.10 or newer.
"""

from __future__ import annotations

import argparse
import json
import posixpath
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

KIT = Path(__file__).resolve().parent
STANDARD = KIT.parent
TEMPLATES = KIT / "template"
DEFAULT_STANDARD_PATH = ".standards/engineering-standard"
PLACEHOLDER = re.compile(r"\{\{([A-Z_]+)\}\}")

_CHECKOUT = (
    "      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1\n"
    "        with:\n"
    "          persist-credentials: false\n"
)
TOOLCHAIN_JOBS = {
    "node": """  node:
    name: Node.js checks
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
{checkout}      - uses: actions/setup-node@8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce # v7.2.0
        with:
          node-version: "24"
      - name: Install from the lock file
        run: if [ -f package-lock.json ]; then npm ci; else echo "no package-lock.json yet"; fi
      - name: Lint, type check, test and build (scripts that exist)
        run: |
          if [ -f package.json ]; then
            npm run lint --if-present
            npm run typecheck --if-present
            npm test --if-present
            npm run build --if-present
          fi
      - name: Dependency audit
        run: if [ -f package-lock.json ]; then npm audit --audit-level=high; fi
""",
    "python": """  python:
    name: Python checks
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
{checkout}      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0
        with:
          python-version: "3.13"
      - name: Install from the lock file
        run: if [ -f requirements.lock ]; then python -m pip install -r requirements.lock; fi
      # Pin ruff, pytest and pip-audit in requirements.lock; each check runs once its tool is installed.
      - name: Lint, test and audit
        run: |
          if python -m ruff --version >/dev/null 2>&1; then python -m ruff format --check . && python -m ruff check .; fi
          if [ -d tests ] && python -m pytest --version >/dev/null 2>&1; then python -m pytest; fi
          if [ -f requirements.lock ] && python -m pip_audit --version >/dev/null 2>&1; then
            python -m pip_audit -r requirements.lock
          fi
""",
    "go": """  go:
    name: Go checks
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
{checkout}      - uses: actions/setup-go@d8cbb8045d7f43706b9177cceb36c1f91a6644d5 # v7.1.0
        with:
          go-version: stable
      - name: Vet and test
        run: |
          if [ -f go.mod ]; then
            test -z "$(gofmt -l .)"
            go vet ./...
            go test -race ./...
          fi
""",
    "java": """  java:
    name: Java checks
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
{checkout}      - uses: actions/setup-java@d1374f8ac74474200d16ef8ecee22c7ae7a51880 # v6.3.0
        with:
          distribution: temurin
          java-version: "25"
      - name: Build and test
        run: |
          if [ -f mvnw ]; then ./mvnw -B verify
          elif [ -f gradlew ]; then ./gradlew build
          fi
""",
    "dotnet": """  dotnet:
    name: .NET checks
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
{checkout}      - uses: actions/setup-dotnet@0f4a354dd5547a28c70b7853dbd95d5b67886e73 # v6.1.0
        with:
          dotnet-version: "10.0.x"
      - name: Build and test
        run: |
          if ls ./*.sln ./*.slnx ./*.csproj >/dev/null 2>&1; then
            dotnet format --verify-no-changes
            dotnet test
            dotnet list package --vulnerable --include-transitive
          fi
""",
    "php": """  php:
    name: PHP checks
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
{checkout}      - uses: shivammathur/setup-php@4424c9aab975b57bd706ee5a39c6b4334d6e4f60 # 2.40.0
        with:
          php-version: "8.4"
          tools: composer
      - name: Install, audit and test
        run: |
          if [ -f composer.lock ]; then
            composer install --no-interaction --prefer-dist
            composer audit --locked
            if [ -f vendor/bin/phpunit ]; then vendor/bin/phpunit; fi
          fi
""",
}
# Every project gets a job that keeps credentials out of the history it pushes.
BASE_JOB = """  repository:
    name: Repository checks
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
{checkout}      - name: No private keys in tracked files
        run: |
          if git grep -nE -e '-----BEGIN ([A-Z]+ )?PRIVATE KEY-----' -- . ':!*.md'; then
            echo "A private key is committed; remove it and rotate it." >&2
            exit 1
          fi
"""


class KitError(Exception):
    pass


@dataclass(frozen=True)
class Choice:
    name: str
    standard_path: str
    stacks: tuple[str, ...]


def load_catalog() -> dict:
    return json.loads((KIT / "stacks.json").read_text(encoding="utf-8"))


def page_title(relative: str) -> str:
    for line in (STANDARD / relative).read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    raise KitError(f"{relative} has no title")


AREA_HEADINGS = {
    "frontend": "Frontend",
    "backend": "Backend",
    "database": "Data",
    "infrastructure": "Delivery and infrastructure",
}


def page_groups(catalog: dict, stacks: tuple[str, ...]) -> list[tuple[str, list[str]]]:
    """(heading, pages): every change, then each chosen area, then each stack, without repeating a page."""
    unknown = [stack for stack in stacks if stack not in catalog["stacks"]]
    if unknown:
        raise KitError(f"unknown stack: {', '.join(unknown)} (see --list)")
    if not stacks:
        raise KitError("choose at least one --stack (see --list)")
    groups: list[tuple[str, list[str]]] = [("Every change", list(catalog["always"]))]
    for area in dict.fromkeys(catalog["stacks"][stack]["area"] for stack in stacks):
        groups.append((AREA_HEADINGS[area], list(catalog["areas"][area])))
    for stack in stacks:
        groups.append((catalog["stacks"][stack]["title"], list(catalog["stacks"][stack]["pages"])))
    seen: set[str] = set()
    result = []
    for heading, pages in groups:
        fresh = [page for page in pages if page not in seen]
        seen.update(fresh)
        if fresh:
            result.append((heading, fresh))
    missing = [page for page in seen if not (STANDARD / page).is_file()]
    if missing:
        raise KitError(f"stacks.json names pages that do not exist: {', '.join(sorted(missing))}")
    return result


def pages_for(catalog: dict, stacks: tuple[str, ...]) -> list[str]:
    return [page for _, pages in page_groups(catalog, stacks) for page in pages]


def ci_jobs(catalog: dict, stacks: tuple[str, ...]) -> str:
    toolchains = []
    for stack in stacks:
        toolchain = catalog["stacks"][stack].get("toolchain")
        if toolchain and toolchain not in toolchains:
            toolchains.append(toolchain)
    jobs = [BASE_JOB] + [TOOLCHAIN_JOBS[toolchain] for toolchain in toolchains]
    return "\n".join(job.format(checkout=_CHECKOUT) for job in jobs).rstrip("\n")


def check_standard_path(value: str) -> str:
    path = value.replace("\\", "/").rstrip("/")
    if not path or path.startswith("/") or re.match(r"^[A-Za-z]:", path):
        raise KitError("--standard-path must be relative to the project root, so links work in every clone")
    if any(part in {"", "."} for part in path.split("/")):
        raise KitError("--standard-path must not contain empty or '.' segments")
    return path


def render(template: Path, output: str, choice: Choice, catalog: dict) -> str:
    """Fill a template. {{STD}} becomes the path from the output file's folder to the standard."""
    depth = len(PurePosixPath(output).parent.parts)  # computed from the text alone, not the current folder
    std = posixpath.normpath("../" * depth + choice.standard_path)
    titles = [catalog["stacks"][stack]["title"] for stack in choice.stacks]
    links = "\n\n".join(
        f"### {heading}\n\n" + "\n".join(f"- [{page_title(page)}]({std}/{page})" for page in pages)
        for heading, pages in page_groups(catalog, choice.stacks)
    )
    values = {
        "PROJECT_NAME": choice.name,
        "STANDARD_PATH": choice.standard_path,
        "STD": std,
        "STACK_TITLES": ", ".join(titles),
        "STANDARD_LINKS": links,
        "CI_JOBS": ci_jobs(catalog, choice.stacks),
    }
    text = template.read_text(encoding="utf-8")
    unknown = sorted({name for name in PLACEHOLDER.findall(text) if name not in values})
    if unknown:
        raise KitError(f"{template.name}: unknown placeholder(s) {unknown}")
    return PLACEHOLDER.sub(lambda match: values[match.group(1)], text)


def outputs() -> dict[str, Path]:
    """Output path in the project -> template, for every *.tmpl file in the kit."""
    return {
        template.relative_to(TEMPLATES).as_posix().removesuffix(".tmpl"): template
        for template in sorted(TEMPLATES.rglob("*.tmpl"))
    }


def plan(target: Path, choice: Choice, *, force: bool = False) -> dict[Path, str]:
    catalog = load_catalog()
    page_groups(catalog, choice.stacks)  # refuse unknown or missing stacks before rendering anything
    if not choice.name.strip() or "\n" in choice.name:
        raise KitError("--name must be one line of text")
    files = {target / output: render(template, output, choice, catalog) for output, template in outputs().items()}
    existing = [path for path in files if path.exists()]
    if existing and not force:
        names = ", ".join(path.relative_to(target).as_posix() for path in existing)
        raise KitError(f"would overwrite {names}; merge by hand or pass --force")
    return files


def write(files: dict[Path, str]) -> None:
    for path, text in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")


def add_submodule(target: Path, url: str, standard_path: str) -> None:
    if not (target / ".git").exists():
        raise KitError(f"{target} is not a Git repository; run 'git init' there first")
    if (target / standard_path).exists():
        raise KitError(f"{standard_path} already exists in {target}")
    subprocess.run(["git", "-C", str(target), "submodule", "add", "--", url, standard_path], check=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("target", nargs="?", type=Path, help="the new project's root folder")
    parser.add_argument("--name", help="project name used in the generated files")
    parser.add_argument("--stack", action="append", default=[], help="a stack from --list; repeat for several")
    parser.add_argument("--standard-path", default=DEFAULT_STANDARD_PATH,
                        help=f"where the project keeps the standard, relative to its root (default {DEFAULT_STANDARD_PATH})")
    parser.add_argument("--add-submodule", metavar="URL",
                        help="also run 'git submodule add URL <standard-path>' in the target")
    parser.add_argument("--force", action="store_true", help="overwrite files that already exist")
    parser.add_argument("--list", action="store_true", help="list the available stacks and exit")
    args = parser.parse_args(argv)

    catalog = load_catalog()
    if args.list:
        for key, stack in catalog["stacks"].items():
            print(f"{key:12} {stack['title']} ({stack['area']})")
        return 0
    if args.target is None or not args.name:
        parser.error("a target folder and --name are required (or use --list)")
    try:
        choice = Choice(args.name.strip(), check_standard_path(args.standard_path), tuple(dict.fromkeys(args.stack)))
        if not args.target.is_dir():
            raise KitError(f"{args.target} is not a folder")
        files = plan(args.target, choice, force=args.force)
        if args.add_submodule:
            add_submodule(args.target, args.add_submodule, choice.standard_path)
        write(files)
    except (KitError, subprocess.CalledProcessError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    for path in files:
        print(f"wrote {path.relative_to(args.target).as_posix()}")
    if not (args.target / choice.standard_path).exists():
        print(f"\nThe links point to {choice.standard_path}, which does not exist yet. Add the standard there,")
        print(f"for example: git submodule add <url-of-the-standard> {choice.standard_path}")
    print("\nNext: fill in 'Project specifics' in AGENTS.md, then commit the files.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
