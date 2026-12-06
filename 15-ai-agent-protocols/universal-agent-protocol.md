---
id: agent.universal-task
status: current
owner: Engineering Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-12-05
---
# Universal agent protocol

## Objective

Give coding agents one reliable workflow for software engineering tasks.

## Scope

All tasks in an existing or new software repository. Product-specific adapters may explain how to load these rules but do not change the requirements hierarchy.

Applicable platform/system/developer instructions and tool permission or safety boundaries constrain this protocol. Within the task, follow the order in [README.md](../README.md): applicable legal, regulatory, contractual, and security obligations; explicit user requirements; project constraints and recorded decisions; repository requirements; recommendations; then context-dependent optimizations.

## Requirements

### Understand

1. Restate the user's objective and observable success condition.
2. Inspect repository instructions, working tree, structure, and relevant files before proposing changes.
3. Identify language, frameworks, build/test commands, integrations, deployment model, and existing architecture from evidence.
4. Read only relevant standards using INDEX.md; inspect ADRs and nearby conventions.
5. Identify security, privacy, data integrity, compatibility, performance, and operational consequences.
6. List material assumptions and unknowns. Ask a targeted question when an answer changes security, data integrity, architecture, or business behavior.

### Plan

For non-trivial work, provide a concise plan with scope, affected areas, verification, risks, and dependencies. Choose the smallest complete change. Preserve current architecture unless there is evidence and a reason to change it. Do not invent business rules, API contracts, credentials, infrastructure, or dependencies.

### Implement

Follow repository conventions and applicable standards. Implement complete behavior, validate inputs, handle failure safely, and keep the diff focused. Avoid unnecessary abstractions, duplicate business logic, and silent security exceptions. Add or update tests for critical behavior and update relevant documentation.

### Verify and report

Review the final diff. Run relevant checks that are available and safe. Report commands and observed results; explicitly name skipped checks and why. Check configuration and migration assumptions, regressions, and security-sensitive changes. State remaining limitations and risks. Never claim a build, test, deployment, or control succeeded without evidence.

## Escalation boundaries

Stop and ask before a consequential choice with unresolved business behavior, destructive data effects, security policy changes, external communication, or production rollout. Continue independent, reversible inspection while awaiting an answer. Do not treat silence or elapsed time as approval.

## AI agent instructions

Use the [planning](planning-protocol.md), [implementation](implementation-protocol.md), [review](code-review-protocol.md), [security review](security-review-protocol.md), and [debugging](debugging-protocol.md) protocols as applicable. Follow README.md precedence. Keep updates concise and make factual claims only.

## Verification checklist

- [ ] Objective and acceptance evidence understood
- [ ] Repository and applicable instructions inspected
- [ ] Relevant standards and decisions consulted
- [ ] Risks and material assumptions surfaced
- [ ] Smallest complete change implemented
- [ ] Relevant checks run and reported truthfully
- [ ] Diff and limitations reviewed

## References

- [AGENTS.md](../AGENTS.md)
- [Definition of done](../00-foundations/definition-of-done.md)

## Last reviewed

2026-12-05
