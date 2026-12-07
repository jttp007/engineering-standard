---
id: template.threat-model
status: current
owner: Security Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Threat model template

Copy this template for each system or significant change, following the [threat modeling standard](../06-security/threat-modeling.md). It follows the four questions of the Threat Modeling Manifesto, as presented in the OWASP Threat Modeling Cheat Sheet (checked 2026-12-07): what are we working on, what can go wrong, what are we going to do about it, and did we do a good enough job. Replace every prompt in angle brackets; write "unknown" rather than guessing, and list unknowns under [Unknowns and assumptions](#unknowns-and-assumptions). A complete worked model of a small service is the [secure FastAPI threat model](../examples/secure-fastapi/THREAT_MODEL.md); an excerpt for a background export feature is at the end of this page.

## System scope and owner

| Field | Value |
| --- | --- |
| System or change | <name and one-sentence purpose> |
| Trigger for this model | <new public endpoint, identity change, sensitive data, new dependency, periodic review> |
| In scope / out of scope | <services, data stores, jobs, third parties> |
| Deployment assumptions | <environment, network exposure, identity provider, regions> |
| Owner / security reviewer | <accountable person> / <reviewer> |
| Version and date | <model version>, <date>; linked to <pull request, design document, or ADR> |

## Assets and data classification

| Asset | Classification | Property that matters (confidentiality, integrity, availability) | Impact if compromised | Owner |
| --- | --- | --- | --- | --- |
| <customer orders> | <confidential, personal data> | <confidentiality, integrity> | <disclosure across tenants; regulatory notification> | <team> |

Include credentials, keys, tokens, logs, backups, audit trails, and tenant boundaries as assets.

## Actors and entry points

| Actor | Trust level | Entry points they can reach | Authentication |
| --- | --- | --- | --- |
| <anonymous internet user> | untrusted | <public API, webhooks> | none |
| <tenant user> | authenticated, tenant-scoped | <API> | <OIDC session> |
| <operator or support> | privileged | <admin console, redrive> | <SSO with MFA> |
| <partner service, job worker> | machine | <queue, internal API> | <workload identity> |

## Data flows and trust boundaries

Draw the flows (a diagram in the repository, or text as below). Mark every trust boundary, where authentication and authorization happen, where data is stored, encrypted, or transformed, and every egress.

```text
[Browser] --HTTPS, session--> |TB1| [API] --SQL, tenant-scoped--> [(Orders DB)]
                                   [API] --outbox--> [(Queue)] --> |TB2| [Export worker] --HTTPS--> [Object storage]
                                   [API] --logs, traces--> [Telemetry pipeline]
TB1: internet to service. TB2: service to worker identity (no user session).
```

## Threats and abuse cases

Walk every flow and boundary with STRIDE (spoofing, tampering, repudiation, information disclosure, denial of service, elevation of privilege); add LINDDUN prompts where personal data is processed, and business-logic abuse cases. Write each threat as actor, path or precondition, asset, and harm.

| ID | Category | Threat (actor, path, asset, harm) | Existing controls | Likelihood and impact, with rationale | Priority |
| --- | --- | --- | --- | --- | --- |
| T1 | <STRIDE letter or abuse> | <...> | <...> | <why this is likely or not; blast radius; evidence> | <high, medium, low> |

Prioritize with the organization's risk method. State the reasoning in words; do not invent numeric precision, and do not use CVSS alone as the business decision. Some teams also weigh the effort to fix; if you do, say so.

## Mitigations and verification

Every material threat gets a response: mitigate, eliminate (remove the feature or component), transfer (and record who owns what remains), or accept (see [Residual risks and authorized decision](#residual-risks-and-authorized-decision)). Each mitigation names where it is enforced and how it is verified.

| Threat | Response | Control and enforcement point | Owner | Verification (negative test, configuration assertion, monitoring signal, recovery exercise) | Status |
| --- | --- | --- | --- | --- | --- |
| T1 | <mitigate> | <tenant filter in the repository query, file and function> | <team> | <test name that proves another tenant's id is refused> | <done, planned by date> |

A mitigation without a verification is a plan, not a control. Link tests by file and name so a reviewer can run them.

## Residual risks and authorized decision

| Risk | Why it remains | Compensating controls | Decision (accept, transfer) | Approved by (accountable human) | Expires or review on |
| --- | --- | --- | --- | --- | --- |
| <...> | <...> | <...> | <accept> | <name, role> | <date, at most 12 months> |

Only an accountable human with the authority to accept organizational risk may approve a row. An AI agent or reviewer may recommend, never accept.

## Review triggers

Revisit this model before a high-impact release and after any of: a new entry point or external exposure, a change to identity, authorization, or tenant model, new sensitive data or a new data store, a new third party or dependency with access to data, a change to deployment or network boundaries, an incident or near miss involving this system, or relevant new threat intelligence. Review at least every <12> months.

## Unknowns and assumptions

| Unknown or assumption | Impact if wrong | How and when it will be resolved | Owner |
| --- | --- | --- | --- |
| <...> | <...> | <...> | <...> |

## Did we do a good enough job?

- [ ] The data-flow diagram matches the deployed system, confirmed by someone who operates it.
- [ ] Every trust boundary and entry point has been walked with STRIDE and abuse cases.
- [ ] Every high and medium threat has a response, an owner, and a verification that runs.
- [ ] Residual risks have an accountable approver and an expiry.
- [ ] Stakeholders beyond the development team (operations, product, privacy) reviewed the model.

## Worked excerpt: order export job

A fictional feature in which a tenant user requests an export of an order, a background job builds it, and the file is stored for download. Verification entries name tests that exist in this repository's examples.

| ID | Category | Threat | Response and control | Verification |
| --- | --- | --- | --- | --- |
| T1 | Elevation of privilege | A tenant user requests the export of another tenant's order by changing the id in the URL. | Mitigate: the tenant comes from the server-side session and every query filters by it; the job payload carries the tenant, and the worker re-checks it. | Cross-tenant tests in the [secure FastAPI example](../examples/secure-fastapi/README.md); the worker re-check is planned (no test yet). |
| T2 | Tampering | A worker whose lease expired keeps running and overwrites the export produced by the worker that took over. | Mitigate: completion and failure updates are fenced by a lease token. | `test_a_zombie_workers_writes_are_rolled_back` in the [background-job example](../examples/background-jobs/README.md). |
| T3 | Spoofing | An internet caller sends a `traceparent` header to join or force-sample internal traces. | Mitigate: untrusted trace context starts a new trace with a link; it is never used for identity. | `test_untrusted_sampled_flag_cannot_force_sampling` in the [observability example](../examples/observability/README.md). |
| T4 | Information disclosure | A database error message containing a connection-string password reaches logs or the client. | Mitigate: generic 500 body; log redaction of URL credentials and `key=value` secrets. | `test_unhandled_error_returns_a_generic_body_and_logs_once` in the observability example. |
| T5 | Repudiation | A user denies having requested an export of sensitive data. | Mitigate: an audit event with actor, tenant, resource, and outcome on a stream that sampling cannot drop. | `test_audit_survives_quiet_diagnostics_and_zero_sampling` in the observability example. |
| T6 | Denial of service | Many export requests exhaust workers and delay other jobs. | Mitigate (planned): a per-tenant limit on queued exports and a separate queue. Residual until built; accepted by <owner> until <date>. | None yet: listed as a residual risk until a test exists. |

## Last reviewed

2026-12-07. The four questions and the response options (mitigate, eliminate, transfer, accept) follow the OWASP Threat Modeling Cheat Sheet, checked on that date; the excerpt's test names were checked against the examples.
