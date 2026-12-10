#!/usr/bin/env python3
"""Set up a new project to follow The Engineering Standard.

Writes AGENTS.md and CLAUDE.md into the target project, linking to the standard through the path
where the project keeps it (a Git submodule by default, or a sibling clone). The files name no
stack: the project records its own stack in AGENTS.md. None of the standard's own maintenance files
(trackers, validators, examples) is copied.

Examples:
  python starter-kit/new_project.py ../my-app --name "My App" --add-submodule <url-of-the-standard>
  python starter-kit/new_project.py ../my-app --name "My App" \\
      --standard-path ../engineering-standard          # a sibling clone instead of a submodule

Standard library only; Python 3.10 or newer.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

KIT = Path(__file__).resolve().parent
STANDARD = KIT.parent
TEMPLATES = KIT / "template"
DEFAULT_STANDARD_PATH = ".standards/engineering-standard"
PLACEHOLDER = re.compile(r"\{\{([A-Z_]+)\}\}")



class KitError(Exception):
    pass


@dataclass(frozen=True)
class Choice:
    name: str
    standard_path: str


def check_standard_path(value: str) -> str:
    path = value.replace("\\", "/").rstrip("/")
    if not path or path.startswith("/") or re.match(r"^[A-Za-z]:", path):
        raise KitError("--standard-path must be relative to the project root, so links work in every clone")
    if any(part in {"", "."} for part in path.split("/")):
        raise KitError("--standard-path must not contain empty or '.' segments")
    return path


def render(template: Path, choice: Choice) -> str:
    """Fill a template. Both files sit in the project root, so {{STD}} is the standard's path itself."""
    values = {"PROJECT_NAME": choice.name, "STANDARD_PATH": choice.standard_path, "STD": choice.standard_path}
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
    if not choice.name.strip() or "\n" in choice.name:
        raise KitError("--name must be one line of text")
    files = {target / output: render(template, choice) for output, template in outputs().items()}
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
    parser.add_argument("--standard-path", default=DEFAULT_STANDARD_PATH,
                        help=f"where the project keeps the standard, relative to its root (default {DEFAULT_STANDARD_PATH})")
    parser.add_argument("--add-submodule", metavar="URL",
                        help="also run 'git submodule add URL <standard-path>' in the target")
    parser.add_argument("--force", action="store_true", help="overwrite files that already exist")
    args = parser.parse_args(argv)

    if args.target is None or not args.name:
        parser.error("a target folder and --name are required")
    try:
        choice = Choice(args.name.strip(), check_standard_path(args.standard_path))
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
