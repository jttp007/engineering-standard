# Starter kit: use the standard in a new project

The standard's root holds files for maintaining the standard itself: `PROGRESS.md`, `QUALITY_ASSESSMENT.md`, `REVIEW_TRACKER.md`, `CHANGELOG.md`, `scripts/` and `examples/`. A new project does not need any of them. It needs a short set of instructions for AI coding agents that point at the pages relevant to its stack, plus CI and a pull request checklist. This kit writes exactly those files into your project and copies nothing else.

## How it fits together

The project keeps the standard as read-only reference material at a fixed path, and its agent files link into it:

```text
my-app/
├── AGENTS.md                         # the project's contract; links to the pages for its stack
├── CLAUDE.md                         # Claude Code: read AGENTS.md first
├── .github/
│   ├── copilot-instructions.md       # Copilot: the essential rules, for surfaces that skip AGENTS.md
│   ├── pull_request_template.md      # checklist based on the standard's definition of done
│   └── workflows/ci.yml              # checks for the chosen toolchains, actions pinned to SHAs
└── .standards/engineering-standard/  # the standard, as a Git submodule pinned to one commit
```

A Git submodule pins the project to one commit of the standard. Updating it is a reviewed change in the project, like any dependency update. A sibling clone (`../engineering-standard`) also works if you do not want a submodule, but then nothing records which version the project followed.

## Set up a project

From a clone of the standard, with Python 3.10 or newer:

```bash
python starter-kit/new_project.py --list                     # the stacks you can choose

cd ../my-app && git init                                       # or an existing repository
python ../engineering-standard/starter-kit/new_project.py . \
  --name "My App" --stack react --stack fastapi --stack postgresql \
  --add-submodule https://github.com/jttp007/engineering-standard.git
```

Then:

1. Fill in **Project specifics** in `AGENTS.md`: build, run, lint and test commands, environments, owners, and any decision that departs from the standard.
2. Review `.github/workflows/ci.yml`. Each job skips a check until the files it needs exist (for example `package-lock.json` or `go.mod`), so it passes on an empty project. Adjust the commands as the project grows.
3. Commit the generated files and the submodule.

Options:

| Option | Effect |
| --- | --- |
| `--stack NAME` | Repeat for each part of the stack. Each stack adds its area's pages (frontend, backend, data, delivery) and its own technology pages; a page shared by two stacks is listed once. |
| `--standard-path PATH` | Where the project keeps the standard, relative to the project root. The default is `.standards/engineering-standard`. Use `../engineering-standard` for a sibling clone. Links in `.github/` files are adjusted for their folder. |
| `--add-submodule URL` | Also runs `git submodule add URL <standard-path>` in the project. Without it, the script prints the command. |
| `--force` | Overwrite files that already exist. Without it, the script writes nothing if any of the five files exists, so it never mixes with your own `AGENTS.md`. Merge such files by hand instead. |

## Working with the standard afterwards

- Clone the project with `git clone --recurse-submodules`, or run `git submodule update --init` after a plain clone, so the links resolve.
- To move to a newer version of the standard, run `git submodule update --remote .standards/engineering-standard`, read the standard's `CHANGELOG.md` for the change, then commit. Re-run the kit with `--force` only if you want regenerated files, and compare the diff.
- Agents read `AGENTS.md` (or `CLAUDE.md`, or the Copilot file) and open linked pages only when a task needs them. Keep the project's own rules in `AGENTS.md`. Do not edit the standard inside the submodule; propose changes to the standard itself instead.

## Adding a stack

Stacks are listed in `stacks.json`: each has a title, an area, the standard pages it adds and, where it has one, a CI toolchain (`node`, `python`, `go`, `java`, `dotnet` or `php`). The CI jobs are in `new_project.py`. After a change, run the tests:

```bash
python -m unittest discover -s starter-kit/tests -v
```

## What the tests check

`tests/test_new_project.py` has 22 tests, and the repository's CI runs them:

- Only the five project files are written.
- No placeholder is left, and GitHub expressions such as `${{ github.ref }}` survive.
- Every link resolves with the standard as a submodule and as a sibling clone.
- Each stack brings its area and its own pages, with no repeats.
- CI jobs follow the toolchains, and every action is pinned to a commit SHA.
- The workflow parses as YAML (when PyYAML is installed).
- The private-key check fails on a committed key but not on documentation that mentions one.
- Existing files are never overwritten without `--force`.
- Unknown stacks, absolute paths and multi-line names are refused.

Eleven deliberate bugs in the script were each caught by a test.

## Limitations

- The generated CI is a starting point, not a complete pipeline. It does not deploy, build container images or produce provenance; see the standard's CI and supply chain page for those.
- The private-key check looks for PEM headers only. Use the platform's secret scanning and push protection as well.
- Which instruction files an agent loads depends on the client and version; see the standard's Copilot adapter notes.
