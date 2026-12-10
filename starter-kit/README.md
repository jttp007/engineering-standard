# Starter kit: use the standard in a new project

The standard's root holds files for maintaining the standard itself: `PROGRESS.md`, `QUALITY_ASSESSMENT.md`, `REVIEW_TRACKER.md`, `CHANGELOG.md`, `scripts/` and `examples/`. A new project does not need any of them. It needs the standard available as reference, and two short files that tell an agent how to use it. This kit writes those two files and nothing else.

## The architecture

```text
my-app/
├── AGENTS.md                         # the project's contract; points at the standard, names no stack
├── CLAUDE.md                         # Claude Code: read AGENTS.md first
└── .standards/engineering-standard/  # the standard, as a Git submodule pinned to one commit
```

A Git submodule pins the project to one commit of the standard. Moving to a newer version is a reviewed change in the project, like a dependency update. A sibling clone (`../engineering-standard`) also works, but then nothing records which version the project followed.

`AGENTS.md` carries the instruction priority, the working rules (verify before claiming, no fabrication, no secrets, Conventional Commits, no push without authorization), and a pointer to the standard's index and universal agent protocol. It lists no technology pages. The agent finds those through the index when a task needs them, and the project records its own stack, commands and owners under **Project specifics**.

## Set up a project

From a clone of the standard, with Python 3.10 or newer and a Git repository for the new project:

```bash
cd ../my-app && git init                       # or use an existing repository
python ../engineering-standard/starter-kit/new_project.py . \
  --name "My App" \
  --add-submodule https://github.com/jttp007/engineering-standard.git
```

Then fill in **Project specifics** in `AGENTS.md` and commit the two files and the submodule.

| Option | Effect |
| --- | --- |
| `--standard-path PATH` | Where the project keeps the standard, relative to its root. The default is `.standards/engineering-standard`; use `../engineering-standard` for a sibling clone. |
| `--add-submodule URL` | Also runs `git submodule add URL <standard-path>`. Without it, the script prints the command. It refuses a folder that already exists at that path. |
| `--force` | Overwrite files that already exist. Without it, the script writes nothing if `AGENTS.md` or `CLAUDE.md` exists, so it never mixes with your own; merge by hand instead. |

## Working with the standard afterwards

- Clone the project with `git clone --recurse-submodules`, or run `git submodule update --init` after a plain clone, so the links resolve.
- To move to a newer version, run `git submodule update --remote .standards/engineering-standard`, read the standard's `CHANGELOG.md`, then commit.
- Do not edit the standard inside the submodule; propose changes to the standard itself.

## Tests

`python -m unittest discover -s starter-kit/tests -v` (12 tests, run in the repository's CI): only the two files are written; they name no stack and leave no placeholder; every link resolves with the standard as a submodule and as a sibling clone; existing files are never overwritten without `--force`; relative paths only and one-line names; `--add-submodule` works against a real Git repository and refuses a non-repository or an existing folder. Twelve deliberate bugs in the script and templates were each caught.

## Limitations

- The kit sets up instructions only. It does not generate CI, a pull request checklist or Copilot instructions; take those from the standard's [CI and supply chain](../07-devops/ci-and-supply-chain.md) page and [pull request template](../17-templates/pull-request.md) when the project needs them.
- Which instruction files an agent loads depends on the client and version.
