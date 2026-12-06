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

1. Define system scope, business goal, assets, data classification, actors, and security assumptions.
2. Draw data flows, stores, processes, trust boundaries, privileged identities, and external dependencies.
3. Identify abuse cases and threats. STRIDE can prompt spoofing, tampering, repudiation, information disclosure, denial of service, and elevation of privilege.
4. Estimate impact and exploit conditions using the organization's method; do not fabricate precision.
5. Select mitigations with owners and verification evidence. Consider prevention, detection, response, and recovery.
6. Record residual risk, decision authority, expiry/review trigger, and changes that invalidate the model.

## Quality rules

Threats should describe an actor, path, asset, and harm. Controls should be testable. Revisit the model after architecture, data, or exposure changes. A diagram or STRIDE pass does not prove completeness.

## AI agent instructions

Use the [threat model template](../17-templates/threat-model.md). Escalate material unresolved risk; do not mark it accepted without authorized human approval.

## References

- OWASP Threat Modeling: https://owasp.org/www-community/Threat_Modeling
- NIST SSDF SP 800-218: https://csrc.nist.gov/pubs/sp/800/218/final

## Last reviewed

2026-12-05
