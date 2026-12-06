---
id: security.threat-modeling
status: draft
owner: Security Engineering
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Threat modeling

## Objective

Identify plausible abuse and failure paths early enough to change design or controls.

## When required

Threat-model new public exposure, identity or authorization changes, sensitive data processing, payment or safety-critical workflows, major trust-boundary changes, and high-impact dependencies. For a minor internal change, do a brief risk check and record why a full model is unnecessary.

## Method

1. **Scope and ownership:** Record system purpose, in/out-of-scope services, deployment assumptions, data classes, business impact, owner, reviewer, and the change/trigger that caused modeling. State what is not yet known.
2. **Assets and actors:** Identify information and service assets (including integrity, availability, credentials, keys, logs, backups, and tenant boundaries), authorized/unauthorized human and machine actors, operator/support roles, and external dependencies. Name the owner and impact if each asset is compromised.
3. **Boundaries and flows:** Draw or narrate components, processes, data stores, network and identity trust boundaries, entry points, egress, protocol, data sensitivity, and privileged paths. Label authentication, authorization, encryption, storage, and transformation points. A DFD should make it possible to trace input to storage/output and response.
4. **Threat identification:** Walk every flow and boundary using STRIDE: spoofing, tampering, repudiation, information disclosure, denial of service, elevation of privilege. Add business-logic abuse cases and relevant OWASP risks. Describe each threat as actor + precondition/path + asset + harm; include existing controls and likely bypasses. STRIDE is a prompt and does not prove coverage.
5. **Risk assessment:** Use the organization-approved risk method. Explain plausible exploit preconditions, exposure, impact/blast radius, uncertainty, and evidence; prioritize with named rationale. Do not invent numeric precision or use CVSS as the only business risk decision. Record unknowns separately.
6. **Treatment:** For each material threat, choose prevention, detection, response, and recovery controls. Link the control to a design decision, implementation location, owner, and verification (negative test, configuration assertion, monitoring signal, or recovery exercise). Avoid vague mitigations such as “sanitize input” without context.
7. **Residual risk:** State remaining threat, rationale, compensating controls, owner, expiry/review trigger, and decision authority. Only an accountable human may accept organizational risk. An agent or reviewer may recommend treatment, not accept it.
8. **Review and verification:** Revisit after material architecture, identity, data, exposure, deployment, dependency, or threat-intelligence changes, and before high-impact release. Confirm controls at their enforcement point; preserve model version and evidence links.

## Quality rules

Threats should describe an actor, path, asset, and harm. Controls should be testable. Revisit the model after architecture, data, or exposure changes. A diagram or STRIDE pass does not prove completeness.

For small, low-impact internal changes, a brief written risk check may replace a full model only when the owner records why boundaries, sensitive data, and privileges are unchanged. A public endpoint, new trust boundary, sensitive data, identity/authorization change, webhook, file/URL processing, or material third-party dependency triggers a full model proportionate to impact.

## AI agent instructions

Use the [threat model template](../17-templates/threat-model.md). Escalate material unresolved risk; do not mark it accepted without authorized human approval.

## References

- [OWASP Threat Modeling](https://owasp.org/www-community/Threat_Modeling) — community methodology reference, reviewed 2026-12-05.
- [NIST SP 800-218 v1.1 Final](https://csrc.nist.gov/pubs/sp/800/218/final), February 2022; SSDF practices for integrating security into development.
- [OWASP Application Security Verification Standard 5.0.0](https://asvs.owasp.org/), stable release 2025-05-30; use scoped requirements to verify mitigations.
- [Threat model template](../17-templates/threat-model.md) and [worked local reference application model](../examples/secure-fastapi/THREAT_MODEL.md).

## Last reviewed

2026-12-05
