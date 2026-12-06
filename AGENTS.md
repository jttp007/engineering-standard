# Agent instructions

This repository is a standards library. Keep its guidance accurate, actionable, focused, and easy to retrieve.

## Before changing standards

1. Read this file, [INDEX.md](INDEX.md), and [CONTRIBUTING.md](CONTRIBUTING.md).
2. Identify the affected topic, its status in [PROGRESS.md](PROGRESS.md), and nearby standards.
3. Preserve the precedence hierarchy in README.md. Higher-priority platform/system/developer instructions and tool permission or safety boundaries constrain this repository; do not claim repository guidance can override them. Do not claim a planned topic is already covered.
4. Verify time-sensitive claims against current authoritative sources and record version or review metadata.
5. For non-trivial changes, state scope, affected documents, validation plan, and unresolved questions before editing.

## Editing requirements

- Make the smallest complete, reviewable change. Prefer a focused standard and cross-reference to duplicating rules.
- Distinguish requirements, recommendations, and context-dependent decisions. Give a reason and decision criteria.
- State applicability, implementation guidance, failure modes, verification, security implications, and agent actions where relevant.
- Use normative MUST/SHOULD language consistently as defined in README.md.
- Never fabricate references, standards compliance, validation results, or technology versions.
- Keep root instructions short; put detailed material in the relevant topic page.
- Update INDEX.md, PROGRESS.md, and review metadata when coverage or status changes.
- Never place credentials, private keys, access tokens, or real sensitive data in examples.

## Repository stewardship and Git

Treat this repository as a maintained engineering product. Keep README.md, INDEX.md, PROGRESS.md, QUALITY_ASSESSMENT.md, REVIEW_TRACKER.md, and CHANGELOG.md synchronized when a change affects them. Preserve the existing baseline and unrelated user work. For a meaningful, independently verifiable batch, run the relevant checks, inspect the full diff, stage only related files, and check staged content for secrets before committing. Use a clear Conventional Commit message. Commit only when the user or task has authorized it; do not rewrite history or push without separate authorization. Report the commit hash only after Git confirms success.

Use SemVer for published releases: MAJOR for breaking standards or agent-contract changes, MINOR for new substantial capabilities, and PATCH for non-breaking corrections. Maintain an Unreleased changelog section. Do not issue a stable release until the release acceptance criteria in QUALITY_ASSESSMENT.md are met.

## Verify before reporting

Run the repository validator after documentation changes. Inspect its full output and correct actionable failures. If a check cannot run, say why. Report what changed, what was checked, observed results, and remaining limitations. A passing structural validator does not establish technical accuracy.

## Applicable standards

Consult only relevant documents through INDEX.md. If instructions conflict, follow the precedence hierarchy in README.md and describe the conflict. Do not make destructive or externally visible changes without explicit authorization.
