---
id: agent.security-review
status: current
owner: Security Engineering
last_reviewed: 2026-12-06
next_review: 2027-06-06
---
# Security review protocol

## Objective

Make security impact explicit during design, implementation, review, and release.

## Required AI review procedure

For every code, configuration, architecture, or documentation change that could affect security, complete and report all ten checks. Mark a check not applicable only with a brief reason; do not silently omit it.

1. **Identify security-sensitive changes.** State the changed assets, data classification, user-visible behavior, deployment surface, and why the change is security relevant (or why it is not).
2. **Understand authentication and authorization boundaries.** Trace identity, session/token lifecycle, roles/policies, privilege transitions, and default-deny behavior touched by the change.
3. **Inspect data access and tenant isolation.** Follow request identity to each read, write, cache, export, job, or query; verify ownership and tenant constraints come from trusted server-side state.
4. **Identify trust boundaries.** Name the actors, entry points, data flows, dependencies, and boundaries crossed; use STRIDE or another risk method where it helps reveal abuse cases.
5. **Evaluate input validation and output handling.** Check schema/type/size limits, business invariants, injection contexts, output encoding, redirects/URLs, uploads, and safe error behavior as applicable.
6. **Check secrets and configuration.** Inspect secret sources, exposure in code/logs/CLI/errors/artifacts, environment defaults, debug mode, network binding, and access to sensitive configuration.
7. **Review dependency and infrastructure risks.** Check changed dependencies, lock/build provenance, permissions, deployment/IaC/container/network settings, resource limits, and relevant advisories within the available scope.
8. **Evaluate logging and privacy implications.** Confirm security events support investigation without collecting credentials, tokens, unnecessary personal data, or untrusted values that enable log injection.
9. **Run appropriate security tests.** Choose tests from the change and threat model; record exact commands, target, versions, outcomes, and skipped checks. Probe only local or other explicitly authorized targets.
10. **Report unresolved risks honestly.** Separate observed facts from assumptions, identify limitations and unverified paths, state residual risks with owner/action, and never infer security from clean scanner output.

## Risk treatment

Fix, mitigate, transfer, or formally accept a risk through an authorized, time-bounded exception with compensating controls. An agent cannot accept organizational risk on behalf of the user.

AI agents MUST obtain explicit human authorization before destructive operations, production security changes, credential rotation, or potentially disruptive infrastructure modifications. A review recommendation does not authorize performing the change.

## AI agent instructions

Do not disclose discovered secrets in output. If a credential appears committed, avoid reproducing it; identify the location safely, recommend revocation and removal from future history as appropriate, and do not claim deletion from history without evidence. Never disable a security control just to make a check pass. Never claim an application is secure merely because automated scanners pass.

## References

- [Threat modeling](../06-security/threat-modeling.md)
- [Security review checklist](../16-checklists/security-review.md)
- [Security architecture baseline](../06-security/security-baseline.md), [authentication](../06-security/authentication.md), [authorization](../06-security/authorization.md), [API security](../06-security/api-security.md), and [security testing](../06-security/security-testing.md)

## Last reviewed

2026-12-06
