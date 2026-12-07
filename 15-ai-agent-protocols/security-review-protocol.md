---
id: agent.security-review
status: current
owner: Security Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Security review protocol

## Objective

Make security impact explicit during design, implementation, review, and release, and produce a review report that a human can check and act on.

## Current context (checked 2026-12-07)

- The reference editions used for mapping are OWASP ASVS 5.0.0 (released 30 May 2025, chapters V1 to V17), the OWASP Top 10:2025, the OWASP API Security Top 10:2023 (still the newest edition), and NIST SSDF (SP 800-218) version 1.1; version 1.2 has been an initial public draft since December 2025, so cite 1.1 for requirements.
- Since 11 September 2026 manufacturers of products with digital elements sold in the EU must report actively exploited vulnerabilities through ENISA's Single Reporting Platform under the Cyber Resilience Act; a review that finds active exploitation is an incident trigger, not only a finding ([vulnerability management](../06-security/vulnerability-management.md)).
- Details and sources for each edition are in the [authoritative sources catalog](../18-reference/authoritative-sources.md).

## Required review procedure

For every code, configuration, architecture, or documentation change that could affect security, complete and report all ten checks. Mark a check not applicable only with a one-line reason; do not silently omit it. The last column maps each step to the rows of the [security review checklist](../16-checklists/security-review.md), whose rows carry the ASVS, Top 10, API Top 10, and SSDF references.

| # | Step | What to do | Checklist rows |
| --- | --- | --- | --- |
| 1 | Identify security-sensitive changes | State the changed assets, data classification, user-visible behavior, deployment surface, and why the change is security relevant, or why it is not. Decide whether a full [threat model](../17-templates/threat-model.md) is needed. | 1 |
| 2 | Understand authentication and authorization boundaries | Trace identity, session and token lifecycle, roles and policies, privilege transitions, and default-deny behavior touched by the change. | 2, 3 |
| 3 | Inspect data access and tenant isolation | Follow request identity to each read, write, cache, export, job, and query; verify ownership and tenant constraints come from trusted server-side state, including in background work. | 3 |
| 4 | Identify trust boundaries | Name the actors, entry points, data flows, dependencies, and boundaries crossed; use STRIDE, and LINDDUN for personal data, to find abuse cases. | 1, 4 |
| 5 | Evaluate input validation and output handling | Check schema, type, size, and nesting limits, business invariants, injection contexts, output encoding, redirects and outbound URLs, uploads, and safe error behavior. | 4, 5 |
| 6 | Check secrets and configuration | Inspect secret sources and exposure in code, logs, command lines, errors, and artifacts; environment defaults, debug mode, network binding, and access to sensitive configuration. | 6, 7 |
| 7 | Review dependency and infrastructure risks | Check changed dependencies against advisories (known exploitation first), lockfiles and build provenance, workflow and deployment permissions, infrastructure as code, containers, network settings, and resource limits, within the available scope. | 9 |
| 8 | Evaluate logging and privacy | Confirm security events support investigation without collecting credentials, tokens, unnecessary personal data, or untrusted values that enable log injection; check retention. | 8, 10 |
| 9 | Run appropriate security tests | Choose tests from the change and threat model; record exact commands, targets, tool versions, outcomes, and skipped checks. Probe only local or explicitly authorized targets. | 11 |
| 10 | Report unresolved risks honestly | Separate observed facts from assumptions, state limitations and unverified paths, and give each residual risk an owner, action, and who may accept it. Never infer security from clean scanner output. | 12, 13, 14 |

## Report format

Produce the review in this shape, in the pull request or the review thread:

```markdown
## Security review: <change title>

Scope: <files, services, environments examined>. Not examined: <what and why>.
Threat model: <link, or "not needed: boundaries, data, and privileges unchanged because ...">

| # | Step | Result | Evidence |
| --- | --- | --- | --- |
| 1 | Security-sensitive changes | <finding or "none"> | <file:line, diff, or note> |
| ... | ... | ... | ... |
| 10 | Unresolved risks | <summary> | <see below> |

### Findings
| ID | Severity | Finding | Evidence | Recommended fix | Owner |

### Residual risks (need a human decision)
| Risk | Why it remains | Who may accept | Suggested review date |

### Tests run
<exact commands, tool versions, results; checks skipped and why>
```

Severity follows the [architecture review checklist](../16-checklists/architecture-review.md#severity-classifications). A review passes only when no CRITICAL finding is open and every HIGH finding is fixed or has an approved, expiring risk acceptance.

## Worked example

A fictional change adds `POST /orders/{order_id}/export`, which enqueues a job that writes a CSV of the order to object storage and returns a download link. The review report, condensed:

| # | Step | Result | Evidence |
| --- | --- | --- | --- |
| 1 | Security-sensitive changes | Yes: new authenticated endpoint, new job, new storage location for personal data (names, addresses). A full threat model was written. | Threat model T1 to T6 (as in the [template's excerpt](../17-templates/threat-model.md#worked-excerpt-order-export-job)). |
| 2 | Authentication and authorization | Endpoint requires a session; the `orders:export` permission is checked in the use case, not only in middleware. | Handler and policy diff; negative test for a viewer role. |
| 3 | Data access and tenant isolation | Finding F1: the worker loads the order by id without the tenant filter, so a forged job payload could export another tenant's order. | Worker query diff; no worker-side tenant test. |
| 4 | Trust boundaries | Boundaries: internet to API, API to queue, worker to object storage. The download link is a signed URL valid for 15 minutes. | Data-flow sketch in the threat model. |
| 5 | Input and output | Order id is validated as a UUID; CSV cells beginning with `=`, `+`, `-`, or `@` are escaped against formula injection. | Validation and escaping tests. |
| 6 | Secrets and configuration | Not applicable: no new secret; the worker uses its existing workload identity for storage. | Configuration diff shows no new keys. |
| 7 | Dependencies and infrastructure | New CSV library pinned in the lockfile; no known vulnerabilities in the advisory databases checked. The storage bucket policy denies public access. | Lockfile diff; advisory scan output; bucket policy. |
| 8 | Logging and privacy | Audit event for each export request with actor, tenant, and order; file contents never logged. Finding F2: exports are kept indefinitely. | Log samples; storage lifecycle configuration missing. |
| 9 | Tests run | Unit and integration tests, the static analyzer, and the dependency scan, all on the local branch; no dynamic scan (no authorized test environment for this service). | Commands and versions in the report. |
| 10 | Unresolved risks | F1 is HIGH and must be fixed before merge. F2 is MEDIUM: recommend a 7-day lifecycle rule; the data owner may accept a longer period. No per-tenant limit on queued exports (denial of service, T6): recommend a limit; product owner to decide. | Residual-risk table. |

Findings: F1 (HIGH) the worker does not re-check the tenant; fix by filtering on the tenant from the job payload and adding a worker-side negative test. F2 (MEDIUM) no retention for export files. The review does not pass until F1 is fixed. The agent recommends, and the named owners decide on F2 and T6.

## Risk treatment

Fix, mitigate, transfer, or formally accept a risk through an authorized, time-bounded exception with compensating controls. An agent cannot accept organizational risk on behalf of the user.

AI agents MUST obtain explicit human authorization before destructive operations, production security changes, credential rotation, or potentially disruptive infrastructure modifications. A review recommendation does not authorize performing the change.

## Stop and escalate

Stop the review and tell the user before continuing when you find: a committed or exposed credential; evidence of active exploitation or a compromise; a step that would touch production or a target you are not authorized to test; or a change whose security impact you cannot assess with the access you have. Report what you saw, where (without reproducing secrets), and what decision is needed.

## AI agent instructions

Do not disclose discovered secrets in output. If a credential appears committed, avoid reproducing it; identify the location safely, recommend revocation and removal from future history as appropriate, and do not claim deletion from history without evidence. Never disable a security control just to make a check pass. Never claim an application is secure merely because automated scanners pass. Report every one of the ten steps, including the ones that do not apply.

## References

- [Security review checklist](../16-checklists/security-review.md) and [threat model template](../17-templates/threat-model.md)
- [Threat modeling](../06-security/threat-modeling.md), [security architecture baseline](../06-security/security-baseline.md), [authentication](../06-security/authentication.md), [authorization](../06-security/authorization.md), [API security](../06-security/api-security.md), [security testing](../06-security/security-testing.md), and [vulnerability management](../06-security/vulnerability-management.md)
- [OWASP ASVS 5.0.0](https://asvs.owasp.org/), [OWASP Top 10:2025](https://top10.owasp.org/2025/), [OWASP API Security Top 10:2023](https://api-security.owasp.org/editions/2023/en/0x11-t10/), and [NIST SP 800-218 v1.1](https://csrc.nist.gov/pubs/sp/800/218/final), editions as listed in the [authoritative sources catalog](../18-reference/authoritative-sources.md)

## Last reviewed

2026-12-07. Edition statuses taken from the authoritative sources catalog and the vulnerability management page, both checked on 2026-12-07; the API Security project page was re-read on that date. The worked example is fictional and has not been applied to a real change by a qualified reviewer.
