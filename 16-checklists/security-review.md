---
id: checklist.security-review
status: current
owner: Security Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Security review checklist

## Purpose and use

Use this checklist for any change that touches authentication, authorization, tenant boundaries, untrusted input, secrets, cryptography, personal or payment data, dependencies, build or deployment permissions, or internet exposure. Follow the [security review protocol](../15-ai-agent-protocols/security-review-protocol.md). A checked box is not proof: for each row, attach the evidence named, or mark it not applicable with a one-line reason. Severity follows the [architecture review checklist](architecture-review.md#severity-classifications): a review passes only when no CRITICAL finding is open and every HIGH finding is fixed or has an approved, expiring risk acceptance.

The source column names the repository standard that holds the requirement and its dated sources, and the matching OWASP ASVS 5.0.0 chapter (published 30 May 2025), OWASP Top 10:2025 category, OWASP API Security Top 10:2023 item, or NIST SSDF v1.1 practice. These references help find detailed requirements; they are not a complete control set or a compliance claim.

## Checks

| # | Check | Evidence to attach | Standard and source |
| --- | --- | --- | --- |
| 1 | Security-sensitive scope, assets, data classification, actors, entry points, trust boundaries, and exposure are stated, with relevant abuse cases. | Threat model or a scope note in the pull request; data-flow sketch for new flows. | [Threat modeling](../06-security/threat-modeling.md); ASVS V15; Top 10 A06; SSDF PW.1 |
| 2 | Authentication, session lifecycle, token validation, and privilege transitions are correct; credentials and recovery flows resist abuse. | Tests for failed and expired logins, rate limits, session expiry and revocation, token signature and audience checks. | [Authentication](../06-security/authentication.md); ASVS V6, V7, V9, V10; Top 10 A07; API2 |
| 3 | Authorization is default-deny and checked on the server for every object, property, and function, including reads, writes, caches, exports, search, and background jobs; tenant ownership comes from the server, not the request. | Negative tests: another tenant's or user's identifier is refused; a lower role cannot call a privileged function or change a protected field. | [Authorization](../06-security/authorization.md); ASVS V8; Top 10 A01; API1, API3, API5 |
| 4 | Untrusted input has schemas and size limits; business rules and sensitive flows are protected from abuse; output is encoded for its context; uploads, outbound URLs (SSRF), and third-party API responses are handled safely. | Tests with malformed, oversized, injected, and unexpected input; limits configured; allow-lists for outbound hosts. | [API security](../06-security/api-security.md), [coding standard](../02-development/coding-standard.md); ASVS V1, V2, V4, V5; Top 10 A05; API4, API6, API7, API10 |
| 5 | Errors are safe and fail closed: no internal details in responses, security checks deny on failure, multi-step changes roll back. | Test of an unexpected error's response body; test that a failing permission or token check denies. | [Error handling](../02-development/error-handling.md); ASVS V16; Top 10 A10 |
| 6 | Secrets come from an approved store, never from code, logs, images, or artifacts; configuration defaults are secure; debug features are off; services bind only where intended. | Secret-scan result; configuration diff; deployed settings for debug and network binding. | [Secrets management](../06-security/secrets-management.md); ASVS V13; Top 10 A02; SSDF PW.9 |
| 7 | Cryptography uses approved libraries and algorithms with managed keys; transport uses current TLS settings and verified certificates. | Library and algorithm list; TLS configuration or scan; key rotation owner. | [TLS and certificates](../09-networking/tls-and-certificates.md); ASVS V11, V12; Top 10 A04 |
| 8 | Personal and payment data is minimized, protected at rest and in transit, excluded from logs and test data, and retained only as long as allowed. | Data inventory for the change; log samples; retention settings. | [Security baseline](../06-security/security-baseline.md), [payment card security](../06-security/payment-card-security.md); ASVS V14 |
| 9 | New and updated dependencies are justified, pinned, and free of known exploited or unaccepted vulnerabilities; build and deployment permissions are least privilege; artifacts have provenance. | Dependency diff with advisory results; lockfile; workflow permissions; provenance or SBOM for release artifacts. | [CI and supply chain](../07-devops/ci-and-supply-chain.md), [vulnerability management](../06-security/vulnerability-management.md); Top 10 A03, A08; SSDF PW.4, PS.1, RV.1 |
| 10 | Security events (logins, permission denials, privilege changes, configuration changes) are logged with enough context to investigate, without credentials, tokens, unnecessary personal data, or unescaped untrusted content, and alerting covers abuse. | Log samples for each event; alert rules or dashboards. | [Observability](../04-backend/observability.md); ASVS V16; Top 10 A09 |
| 11 | Risk-based security tests and tools ran on authorized targets only; exact scope, tool versions, results, and skipped checks are recorded. | Test and scan output with versions; list of checks not run and why. | [Security testing](../06-security/security-testing.md); SSDF PW.7, PW.8 |
| 12 | Each finding and residual risk states evidence, uncertainty, severity rationale, owner, fix or mitigation, due date, and who may accept it; a passing scanner is not treated as proof. | Findings list; approved risk acceptances with expiry. | [Vulnerability management](../06-security/vulnerability-management.md); SSDF RV.2 |
| 13 | Destructive actions, production security changes, credential rotation, and potentially disruptive infrastructure changes have explicit human authorization before they run. | Named approver and approval record. | [Security review protocol](../15-ai-agent-protocols/security-review-protocol.md) |
| 14 | Incident readiness for the change is known: where evidence is kept, how to revoke credentials or sessions, who decides on notification, and how to recover. | Runbook or incident plan link; revocation path tested where feasible. | [Incident management](../12-reliability-and-sre/incident-management.md) |

## Last reviewed

2026-12-07. Mapping checked against the ASVS 5.0.x chapter list in the OWASP Cheat Sheet Series index and the OWASP Top 10:2025 categories on 2026-12-07; API Top 10:2023 and SSDF v1.1 identifiers come from the security standards' sources checked on 2026-12-05.
