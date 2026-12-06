---
id: security.baseline
status: draft
owner: Security Engineering
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Security baseline

## Objective

Make security a lifecycle property, from requirements and design through operation and incident response.

## Requirements

- Classify sensitive data and identify owners, trust boundaries, entry points, and threats before high-impact design decisions.
- Use secure defaults, least privilege, defense in depth, and deny-by-default authorization for protected actions.
- Authenticate identities with established, maintained protocols and libraries. Authorize every operation and target object server-side.
- Validate inputs using allowlists and context-specific parsers; encode output for its destination. Use parameterized database operations.
- Protect secrets with managed secret storage, narrow access, audit, rotation, and revocation. Keep secrets out of source, images, logs, and client bundles.
- Use supported cryptography and key management. Do not design custom cryptographic protocols. Enforce authenticated transport with current platform guidance.
- Protect session cookies with Secure, HttpOnly, and appropriate SameSite attributes. Prevent CSRF for cookie-authenticated state changes. Use secure session rotation and expiration.
- Review dependency and build provenance, pin and update dependencies, scan relevant artifacts, and provide a process to remediate vulnerabilities.
- Record security-relevant events without logging credentials, tokens, full sensitive payloads, or unnecessary personal data.
- Maintain a vulnerability response path, incident contacts, evidence handling, customer impact assessment, and recovery plan.

## Authentication and tokens

Use OAuth 2.0 and OpenID Connect profiles appropriate to the client. Public clients should use Authorization Code with PKCE where applicable; never embed client secrets in native or browser clients. Validate JWT algorithm against a fixed allowlist, signature, issuer, audience, time claims, key lifecycle, and token purpose. Prefer opaque reference tokens when centralized revocation and simplicity fit. Do not accept a token merely because its signature parses.

Authentication establishes an identity; authorization evaluates an identity against an action, resource, and context. Enforce tenant/object boundaries on every read and write. Use MFA and phishing-resistant methods for privileged access where supported by threat and policy.

Select role-based access control (RBAC) when permissions align to stable job roles; use attribute-based access control (ABAC) when resource, subject, action, or environmental attributes materially affect policy. Both need least privilege, policy ownership, audit, and tests for denied access. A Zero Trust design evaluates identity and context; network location alone does not grant trust.

## Web and API risk coverage

Use the OWASP Top 10:2025 as an awareness checklist, not as an exhaustive control catalog. It highlights application risks including broken access control, misconfiguration, supply-chain failures, cryptographic failures, injection, insecure design, authentication failures, integrity failures, security logging failures, and mishandling exceptional conditions. Use the OWASP API Security Top 10 for API-specific abuse cases such as object-level authorization, resource consumption, and unsafe trust in API responses.

Apply context-aware protections for XSS, CSRF, SSRF, injection, unsafe redirects, file upload, deserialization, and request smuggling as relevant. For SSRF, restrict destination schemes/addresses, resolve and validate safely, block metadata endpoints, and enforce network egress policy.

## Security testing and remediation

Combine code review, static analysis, dependency and secret scanning, dynamic testing, authorization tests, and threat-driven penetration testing according to risk. Scanner output is evidence, not proof of absence. Triage vulnerabilities by exploitability, exposure, impact, and available mitigations; assign an owner and deadline under the organization's policy.

## Anti-patterns

Security by obscurity; client-side-only authorization; custom token or password cryptography; broad wildcard CORS; long-lived shared credentials; disabling checks to pass CI; treating a Top 10 list or scanner as complete coverage.

## AI agent instructions

Follow [threat modeling](threat-modeling.md) and the [security review protocol](../15-ai-agent-protocols/security-review-protocol.md) for material changes. Never expose secrets or accept security risk on behalf of a human owner.

## Verification checklist

- [ ] Assets, trust boundaries, and abuse paths considered
- [ ] Authentication, authorization, and tenant isolation verified
- [ ] Input, output, session, network, and data protections checked
- [ ] Dependencies, builds, secrets, logging, and privacy reviewed
- [ ] Findings have evidence, owner, disposition, and timeline

## References

- OWASP Top 10:2025: https://top10.owasp.org/
- OWASP API Security: https://owasp.org/www-project-api-security/
- OWASP Cheat Sheet Series: https://cheatsheetseries.owasp.org/
- NIST SSDF SP 800-218: https://csrc.nist.gov/pubs/sp/800/218/final
- NIST SSDF publications (including draft revisions): https://csrc.nist.gov/projects/ssdf/publications
- NIST Digital Identity Guidelines: https://pages.nist.gov/800-63-4/

## Last reviewed

2026-12-05
