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

- Integrate security into requirements, design, implementation, verification, release, operations, and retirement. Assign an accountable risk owner and security contact; define data classification, abuse cases, security requirements, and verification evidence for the product's exposure and impact.
- Make the secure path the default: minimize exposed functionality and privileges, fail closed for protected operations, isolate tenants and environments, and provide safe configuration without shifting avoidable security burden to users.
- Use established authentication protocols and maintained libraries. Authorize every operation, function, object, and sensitive property server-side. See [authentication](authentication.md) and [authorization](authorization.md).
- Validate input against explicit schemas and domain rules; encode output for its final context; parameterize database operations; bound resource use; and use egress controls for server-side network fetches. See [secure coding](../02-development/coding-standard.md) and [API security](api-security.md).
- Classify data and minimize collection, retention, replication, telemetry, and access. Protect data in transit and at rest according to threat, contractual obligations, and recovery needs. Define key ownership and backup/deletion behavior. Card payments follow [payment card security](payment-card-security.md).
- Protect secrets and workload identities through least privilege, approved storage, access audit, rotation/revocation, and exposure response. Keep credentials out of source, images, client bundles, logs, and support artifacts; see [secrets management](secrets-management.md).
- Build and release traceable artifacts from reviewed source and controlled dependencies. Review dependency provenance and advisories; scan code, secrets, infrastructure, and images where those artifacts exist. Assign and verify remediation through [vulnerability management](vulnerability-management.md).
- Log security-relevant decisions and operational signals with privacy, integrity, retention, access, alert, and incident requirements. Never log credentials, raw tokens, or unnecessary sensitive payloads. Handle personal data as in [privacy and personal data](privacy-and-personal-data.md).
- Maintain tested response, continuity, backup/restore, key compromise, identity recovery, and secure deletion processes. Security does not end at deployment.

## Frameworks and applicability

Use [OWASP Top 10:2025](https://top10.owasp.org/2025/) as a web application awareness taxonomy, not a complete control set, risk ranking for this product, or compliance certification. Its 2025 categories are Broken Access Control; Security Misconfiguration; Software Supply Chain Failures; Cryptographic Failures; Injection; Insecure Design; Authentication Failures; Software or Data Integrity Failures; Security Logging and Alerting Failures; and Mishandling of Exceptional Conditions. Map relevant risks to concrete requirements and tests.

Use [OWASP API Security Top 10:2023](https://api-security.owasp.org/editions/2023/en/0x11-t10/) for API abuse prompts. Use [OWASP ASVS 5.0.0](https://asvs.owasp.org/) to select explicit, scoped verification requirements; do not claim ASVS compliance without a defined scope, version, level, evidence, and review. Integrate [NIST SSDF SP 800-218 v1.1 (Final, February 2022)](https://csrc.nist.gov/pubs/sp/800/218/final) into the delivery lifecycle. NIST SP 800-218 Rev. 1 / SSDF v1.2 was an [Initial Public Draft published 2025-12-17](https://csrc.nist.gov/pubs/sp/800/218/r1/ipd) at this review date; do not represent the draft as final. CISA's Secure by Design and Default principles reinforce product-owner responsibility and safer defaults; adapt them to the product context.

OWASP Top 10 and ASVS focus on application controls; SSDF addresses development practices; NIST identity guidance is scoped to digital identity programs; OAuth/OIDC security is protocol/profile-specific. These references complement risk analysis and applicable laws/contracts; they do not automatically make recommendations mandatory for every system.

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

## References (editions verified 2026-12-05)

- [OWASP Top 10:2025](https://top10.owasp.org/2025/).
- [OWASP API Security Top 10:2023](https://api-security.owasp.org/editions/2023/en/0x11-t10/).
- [OWASP ASVS 5.0.0 stable release](https://asvs.owasp.org/downloads/), published 2025-05-30.
- [NIST SP 800-218 v1.1 Final](https://csrc.nist.gov/pubs/sp/800/218/final), published 2022-02-03; [SP 800-218 Rev. 1 / v1.2 Initial Public Draft](https://csrc.nist.gov/pubs/sp/800/218/r1/ipd), published 2025-12-17 (draft).
- [NIST SP 800-63-4 / 63B-4 Final](https://csrc.nist.gov/pubs/sp/800/63/4/final), published 2025-07-31; scope is digital identity for US federal systems.
- [IETF RFC 9700 / BCP 240](https://www.rfc-editor.org/rfc/rfc9700.html), OAuth 2.0 Security Best Current Practice, 2025-01.
- [CISA Secure by Design](https://www.cisa.gov/securebydesign).

## References

- OWASP Top 10:2025: https://top10.owasp.org/
- OWASP API Security: https://owasp.org/www-project-api-security/
- OWASP Cheat Sheet Series: https://cheatsheetseries.owasp.org/
- NIST SSDF SP 800-218: https://csrc.nist.gov/pubs/sp/800/218/final
- NIST SSDF publications (including draft revisions): https://csrc.nist.gov/projects/ssdf/publications
- NIST Digital Identity Guidelines: https://pages.nist.gov/800-63-4/

## Last reviewed

2026-12-05
