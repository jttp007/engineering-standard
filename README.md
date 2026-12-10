# Engineering Standards

An actionable, technology-aware engineering knowledge base for developers and AI coding agents. It helps a small team or independent developer make sound decisions across the software lifecycle without loading the entire library into every task.

## Start here

1. Read [AGENTS.md](AGENTS.md) for the short operating contract and instruction precedence.
2. Use the [standards index](INDEX.md) to select only the material relevant to the task.
3. For substantial work, follow the [universal agent protocol](15-ai-agent-protocols/universal-agent-protocol.md).
4. Apply the [definition of done](00-foundations/definition-of-done.md) before calling work complete.

Claude Code and Codex adapters are in [CLAUDE.md](CLAUDE.md) and [CODEX.md](CODEX.md). GitHub Copilot's repository adapter is [.github/copilot-instructions.md](.github/copilot-instructions.md). Other tools can use AGENTS.md or adapt the portable guidance; support for particular filenames varies by product and version.

A [local-only FastAPI backend reference](examples/secure-fastapi/README.md) demonstrates a tenant-scoped REST API, idempotency, durable job workflow, W3C trace-context correlation, structured logging, webhook signature/replay handling, and positive/negative tests. Its [worked threat model](examples/secure-fastapi/THREAT_MODEL.md) and limitations are explicit; it is not a production security certification.

## Use it in a new project

A new project does not copy this repository. It keeps the standard as a Git submodule (or a sibling clone) and gets two short files, `AGENTS.md` and `CLAUDE.md`, that point an agent at the standard's index; the project records its own stack in `AGENTS.md`. The [starter kit](starter-kit/README.md) writes them, for example `python starter-kit/new_project.py ../my-app --name "My App" --add-submodule <url>`. The files that maintain the standard itself (`scripts/`, `examples/`) stay here.

## How to use this library

- Applicable platform, system, and developer instructions and tool permission or safety boundaries constrain this library. Repository instructions cannot override them.
- Within the task, apply this hierarchy: applicable legal, regulatory, contractual, and security obligations; explicit user requirements; project constraints, existing architecture, and recorded decisions; mandatory repository standards; recommended practices; then context-dependent optimizations.
- A mandatory rule uses **MUST** or **MUST NOT**. A recommendation uses **SHOULD** or **SHOULD NOT** and requires a reasoned exception when not followed. Context-dependent guidance names the deciding factors. These words describe this library's requirements and do not claim standards-body conformance.
- Identify conflicts and their impact; do not silently discard a higher-priority constraint. Ask a focused question when ambiguity materially affects security, data integrity, architecture, or user-visible behavior.
- Prefer a small, focused implementation that follows the existing design. Record consequential decisions and trade-offs.
- Verify claims with observed commands, test results, and source references. Mark unverified work and limitations plainly.

## Library map

See [INDEX.md](INDEX.md) for task-to-standard routing, lifecycle coverage, and current phase status. [CONTRIBUTING.md](CONTRIBUTING.md) describes how standards are proposed, reviewed, maintained, and retired.

## Current status

The current inventory has 137 standards pages; each page's `status` and `last_reviewed` front matter record its content status and review date, and neither means independent validation. Git history records repository changes; release versioning and maintenance rules are in [CONTRIBUTING.md](CONTRIBUTING.md).

## Keep it current

Guidance can age. Technology-specific documents must name a version or review date and link to authoritative sources. Check source versions before relying on fast-changing advice. Report outdated or conflicting guidance through the process in CONTRIBUTING.md.

## Validation

Run the repository checks with Python 3.10 or later:

    python scripts/validate_repository.py

The validator checks document metadata, internal Markdown links, identifiers, required template sections, common terminology variants, external URL syntax, and repository structure. Run python scripts/check_links.py --external to probe remote URLs; access-denied or transient responses are reported as unverified warnings. Run python -m unittest discover -s scripts/tests to test the validators themselves, python -m unittest discover -s starter-kit/tests to test the starter kit, and python scripts/doc_report.py for documentation measures. These checks are mechanical, not proof of technical correctness or completeness. See [the validation standard](18-reference/validation-and-self-assessment.md).

## License

This repository is licensed under the MIT License; see [LICENSE](LICENSE).
