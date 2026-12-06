---
id: checklist.security-review
status: current
owner: Security Engineering
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Security review checklist

- [ ] Assets, data classification, actors, exposure, and trust boundaries are mapped.
- [ ] Authentication, session security, authorization, object-level access, and least privilege are tested.
- [ ] Input parsing, output encoding, SQL/command execution, file handling, and SSRF paths are reviewed.
- [ ] TLS, cryptography, key lifecycle, secret exposure, and secure defaults are checked.
- [ ] Dependency, source, build, artifact, CI permissions, and deployment supply chain are assessed.
- [ ] Rate/resource limits, abuse cases, logging, privacy, retention, and audit needs are covered.
- [ ] Threat mitigations have verification evidence; scanner gaps are understood.
- [ ] Vulnerability findings have severity rationale, owner, treatment, due date, and exception authority.
- [ ] Incident, evidence, revocation, notification, and recovery paths are known.

## Last reviewed

2026-12-05
