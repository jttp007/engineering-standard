# GitHub Copilot repository instructions

This repository is a standards library. [AGENTS.md](../AGENTS.md) is the full, portable contract; this file repeats its essential rules because some Copilot surfaces (Chat on GitHub.com, Visual Studio and Eclipse chat) load this file but not `AGENTS.md`, so a rule that exists only behind a link may never reach them. Surfaces that also load `AGENTS.md` or `CLAUDE.md` (the cloud agent, code review on GitHub.com, Copilot CLI) receive the same rules from each. If anything here seems to differ from AGENTS.md, follow AGENTS.md and report the difference.

## Priority

Follow the priority hierarchy in [README.md](../README.md). Repository instructions cannot override higher-priority platform, system or developer instructions, tool permission or safety boundaries, or applicable legal, security, user and project constraints.

## Working on this repository

- Use [INDEX.md](../INDEX.md) to find only the standards relevant to the task, and follow the matching protocol under `15-ai-agent-protocols/`.
- Inspect the existing repository before proposing changes. Preserve established architecture and unrelated work. Make the smallest complete, reviewable change.
- Use MUST and SHOULD as README.md defines them. Never fabricate references, versions, standards compliance or test results, and never put credentials or real sensitive data in examples.
- After a documentation change, run `python scripts/validate_repository.py` and `python scripts/doc_report.py` and fix what they report. Keep README.md, INDEX.md, PROGRESS.md, QUALITY_ASSESSMENT.md, REVIEW_TRACKER.md and CHANGELOG.md in step when a change affects them.
- Commit only when authorized, with a Conventional Commit message, staging only related files after checking them for secrets. Do not rewrite history or push without separate authorization.
- Report what changed, the checks you ran with their results, and what remains unverified. A passing validator does not establish technical accuracy.
