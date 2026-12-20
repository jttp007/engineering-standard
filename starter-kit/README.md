# Starter kit: use the standard in a new project

The standard's root holds files for maintaining the standard itself: `scripts/` and `examples/`. A new project does not need any of them. It needs the standard available as reference, and two short files that tell an agent how to use it. This kit writes those two files and nothing else.

## The architecture

```text
projects/
├── engineering-standard/   # the standard, a separate clone shared by every project
└── my-app/
    ├── AGENTS.md           # the project's contract; points at ../engineering-standard, names no stack
    └── CLAUDE.md           # Claude Code: read AGENTS.md first
```

The standard lives in its own folder next to the project and is shared by every project, so there is one copy to update. The trade-off: nothing in the project records which version of the standard it followed. Record the version in a decision record when that matters.

`AGENTS.md` carries the instruction priority, the working rules (verify before claiming, no fabrication, no secrets, Conventional Commits, no push without authorization), and a pointer to the standard's index and universal agent protocol. It lists no technology pages. The agent finds those through the index when a task needs them, and the project records its own stack, commands and owners under **Project specifics**.

## Set up a project

Clone the standard next to the project (Python 3.10 or newer), then run the script from the project:

```bash
git clone https://github.com/jttp007/engineering-standard.git ../engineering-standard   # once
python ../engineering-standard/starter-kit/new_project.py . --name "My App"
```

Then fill in **Project specifics** in `AGENTS.md` and commit the two files.

| Option | Effect |
| --- | --- |
| `--standard-path PATH` | Where the project keeps the standard, relative to its root. The default is `../engineering-standard`. |
| `--force` | Overwrite files that already exist. Without it, the script writes nothing if `AGENTS.md` or `CLAUDE.md` exists, so it never mixes with your own; merge by hand instead. |

## Working with the standard afterwards

- On a new machine, clone the standard next to the project so the links resolve.
- To move to a newer version, run `git pull` in the standard's folder and read its Git log for the range.
- Do not edit the standard from inside a project; propose changes to the standard itself.

## Tests

`python -m unittest discover -s starter-kit/tests -v` (run in the repository's CI): only the two files are written; they name no stack and leave no placeholder; every link resolves with a sibling clone; existing files are never overwritten without `--force`; relative paths only and one-line names. The link test creates a symlink, which needs Developer Mode or an elevated shell on Windows.

## Limitations

- The kit sets up instructions only. It does not generate CI, a pull request checklist or Copilot instructions; take those from the standard's [CI and supply chain](../07-devops/ci-and-supply-chain.md) page and [pull request template](../17-templates/pull-request.md) when the project needs them.
- Which instruction files an agent loads depends on the client and version.
