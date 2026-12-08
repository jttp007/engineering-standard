---
id: development.project-documentation
status: draft
owner: Documentation Maintainer
last_reviewed: 2026-12-08
next_review: 2027-06-08
---
# Project documentation

## Objective

Help a maintainer understand, build, test, deploy, secure, and operate a project, with instructions that are checked so they stay true.

## Scope

Covers a project's README, setup and command documentation, configuration, architecture and operations notes, recorded results, and how to keep them accurate. How this repository's own standards pages are written is in the [repository documentation standard](../18-reference/documentation-standard.md). Decision records are in the [ADR template](../17-templates/architecture-decision-record.md).

## Requirements

### What the README covers

A project README answers, in this order, what a new maintainer needs first:

| Section | Contents |
| --- | --- |
| Purpose | What the project does, for whom, and what it does not do. |
| Prerequisites | Runtimes and tools with the versions the project is tested on (for example "Node.js 22.18 or newer"), and any service it needs. |
| Setup and commands | Copy-and-paste commands to install, build, test, lint, type-check and run, in the order a newcomer runs them. Label destructive and optional commands. |
| Configuration | Every setting by name, its default, whether it is secret, and a safe example value. Never a real secret. |
| Architecture | Components, data flow and boundaries; link the decision records for non-obvious choices. |
| Contracts | API, event or file formats, with the generated reference kept beside the source contract. |
| Operations | Deployment, migration and rollback, recovery, monitoring, and who owns and supports it. |
| Limits | What is not covered, tested or supported. |

- Put instructions next to the code when local context matters, and link them from the README. Document why for non-obvious decisions and what for behaviour.
- Keep one source for each fact. Link to it rather than copying commands or settings into several files.

### Keep documentation true

- Update documentation in the same change as the behaviour it describes.
- Run every command you document, in a clean environment where feasible, and state the environment it needs. Do not document a command you have not run.
- Check documentation mechanically where you can. In CI, fail when a README names a package script that does not exist, or lists a file that is not in the repository. A file renamed in code and not in the README is the commonest drift.
- Take reported numbers (test counts, sizes, timings, scores) from tool output, not from memory, and give the date and versions they were measured with.
- Remove obsolete setup paths and dead links when you find them.

### Recorded results

When a project publishes results (a benchmark, an audit, a test run), record the date, the environment and versions, the exact numbers, what was found, and the limits. A result without its conditions cannot be reproduced or compared.

## Recommended practices

- Give each example or sub-project its own README with the same sections, sized to the project.
- Start a README from the table above and delete the rows that do not apply, rather than writing from a blank page.
- Keep a changelog for anything other people depend on; see [Git and change management](../13-git-and-workflows/git-and-change-management.md).
- Write for someone who has the repository and the tools but not the author's memory.

## Implementation examples

The README of each example in this repository follows the same order: what it contains (a table of files and what each does), what the tests check, how to run it, the recorded result with versions and findings, and its limits. A shortened form:

```markdown
## Run it

Node.js 22.18 or newer and Google Chrome.

    npm ci
    npm audit
    npm test   # tokens, CSS check, type check, lint, unit tests, build, browser tests

## Recorded result

On 2026-12-08 with Node.js 22.23.5 and Playwright 1.65.2 on Chromium build 1243,
all 64 test cases passed and npm audit reported no vulnerabilities.
```

The check that keeps those READMEs honest is `scripts/doc_report.py`: for each `examples/*/README.md` it fails when `npm run <name>` is not a script in `package.json`, or when a path in the first column of a table does not exist in the example (paths may be relative to a source folder, Java and C# classes may omit the extension, and build output such as `dist/` is skipped).

## Evidence

On 2026-12-08 `scripts/doc_report.py` checked the 30 example READMEs in this repository and found no missing scripts or files. Its 9 tests in `scripts/tests/test_doc_report.py` show it reports a missing script, a missing file and a missing folder, accepts paths relative to a source folder and classes without extensions, and ignores tables inside code fences, build output and installed packages. Fifteen deliberate bugs were run against the script. The first run, of 14, caught 13; the survivor exposed an inline-code pattern that matched across lines and hid the contents of code fences, which was fixed. All 15 are now caught. The check runs in CI. Two earlier drifts in this repository were not mechanical and were caught by hand: a README that reported 20 tests where the runner counted 15, and a README that described Lighthouse runs as desktop when the settings were mobile. Both are why reported numbers must come from tool output.

## Anti-patterns

- A README that lists commands nobody has run, or files that were renamed.
- Configuration documented with real credentials, or settings that exist only in someone's shell history.
- Test counts, scores or timings copied from an earlier run without a date.
- The same command documented in three places, each slightly different.
- Documentation updated in a later "docs" change, after the behaviour shipped.

## Security considerations

Never include secrets, tokens, internal hostnames or personal data in documentation or examples; use placeholders that cannot work. Label commands that delete data or change production. Documentation is read by agents as well as people: keep instructions in documentation clearly separate from untrusted content quoted in it.

## AI agent instructions

Verify instructions against the actual scripts, configuration and runtime behaviour before writing them. Do not invent environment variables, endpoints, scripts or file names. Take numbers from the output of the run you report, with its date and versions. When you change behaviour, update the documentation in the same change.

## Verification checklist

- [ ] README covers purpose, prerequisites with versions, commands, configuration, architecture, operations and limits.
- [ ] Every documented command was run; destructive commands are labelled.
- [ ] Scripts and files named in documentation exist (checked in CI where possible).
- [ ] Reported numbers have a date, versions and the run they came from.
- [ ] No secrets or real credentials.

## References

- [Repository documentation standard](../18-reference/documentation-standard.md)
- [Validation and self-assessment](../18-reference/validation-and-self-assessment.md)
- [Diátaxis](https://diataxis.fr/), a framework for organising technical documentation by reader need; checked 2026-12-08.
- [npm: scripts](https://docs.npmjs.com/cli/v11/using-npm/scripts) for the package scripts the README check reads.

## Last reviewed

2026-12-08
