---
id: agent.security-review
status: current
owner: Security Engineering
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Security review protocol

## Objective

Make security impact explicit during design, implementation, review, and release.

## Procedure

1. Identify assets, data classification, actors, trust boundaries, entry points, and dependencies.
2. Consider abuse cases and relevant threat categories; use STRIDE as a prompt, not as proof of completeness.
3. Verify authentication, authorization, validation, output encoding, secret handling, cryptography, and safe defaults.
4. Check dependency, build, deployment, access-control, logging, privacy, and incident implications.
5. Review tests and security tooling as evidence. Understand their scope and blind spots.
6. Record findings with severity rationale, evidence, owner, mitigation, and due date.
7. Escalate exploitable or high-impact unresolved risks to the accountable security and product owner before release.

## Risk treatment

Fix, mitigate, transfer, or formally accept a risk through an authorized, time-bounded exception with compensating controls. An agent cannot accept organizational risk on behalf of the user.

## AI agent instructions

Do not disclose discovered secrets in output. If a credential appears committed, avoid reproducing it; identify the location safely, recommend revocation and removal from future history as appropriate, and do not claim deletion from history without evidence. Never disable a security control just to make a check pass.

## References

- [Threat modeling](../06-security/threat-modeling.md)
- [Security review checklist](../16-checklists/security-review.md)

## Last reviewed

2026-12-05
