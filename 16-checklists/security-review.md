---
id: checklist.security-review
status: current
owner: Security Engineering
last_reviewed: 2026-12-06
next_review: 2027-06-06
---
# Security review checklist

- [ ] Security-sensitive scope, assets, data classification, behavior, actors, and exposure are stated.
- [ ] Authentication and authorization boundaries, session lifecycle, privilege transitions, and default-deny behavior are checked.
- [ ] Reads, writes, caches, exports, and jobs enforce server-derived ownership and tenant isolation.
- [ ] Trust boundaries, data flows, entry points, dependencies, and relevant abuse cases are identified.
- [ ] Input schemas/limits, business invariants, injection contexts, output handling, uploads/SSRF, and safe errors are reviewed as applicable.
- [ ] Secret sources, logging/artifact exposure, configuration defaults, debug mode, network binding, and sensitive access are checked.
- [ ] Dependency/advisory, build provenance, permissions, infrastructure, and resource risks are reviewed within scope.
- [ ] Security logs support investigation while avoiding credentials, tokens, unnecessary personal data, and untrusted log content.
- [ ] Risk-derived tests and tools are run on authorized targets; exact scope, versions, outcomes, and skipped checks are recorded.
- [ ] Findings and residual risks state evidence, uncertainty, severity rationale, owner, mitigation, due date, and exception authority; scanner passes are not treated as proof.
- [ ] Destructive, production security, credential-rotation, and potentially disruptive infrastructure actions have explicit human authorization before execution.
- [ ] Incident evidence, revocation, notification, and recovery paths are known where relevant.

## Last reviewed

2026-12-06
