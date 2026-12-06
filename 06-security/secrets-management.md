---
id: security.secrets-management
status: draft
owner: Security and Platform Engineering
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Secrets management

## Objective

Control secret material across creation, access, use, rotation, revocation, backup, and disposal. Secret managers reduce exposure only when identity, access policy, consumers, and lifecycle are also controlled.

## Requirements

- Inventory secret classes, owners, consumers, purpose, environment, privileges, expiry/rotation trigger, and revocation procedure. Prefer workload identity and short-lived credentials over static secrets.
- Generate secrets using approved cryptographic randomness and the consuming protocol's required format/entropy. Do not create credentials from usernames, timestamps, repository names, or predictable seeds. Use separate credentials by environment and service; prohibit shared human/service credentials where attributable identities are available.
- Store production secrets in an approved secret manager, KMS/HSM-backed store, or platform facility with encryption, access logging, backup/recovery, and availability appropriate to risk. Scope read permissions to exact identities and secret paths. Separate secret administration from routine workload access. Require MFA and audited break-glass access for humans with privileged access.
- Deliver secrets at runtime through authenticated channels or file descriptors/volume mounts with restrictive permissions; keep them out of command-line arguments, source, checked-in configuration, image layers, build logs, crash dumps, browser bundles, telemetry, and test fixtures. Environment variables may be exposed in process inspection, dumps, child processes, or diagnostics; use them only when the platform threat model accepts those risks.
- Rotate on a defined schedule or event where required by policy, and promptly after suspected exposure, personnel/service change, or compromise. Design overlapping key versions and staged consumer rollout to avoid outages. Verify old credentials are revoked and unused. Rotation does not remove historical copies or make a leaked secret safe.
- Use distinct keys for encryption, signing, authentication, and derivation. Do not use application secrets directly as encryption keys; use envelope encryption/key wrapping through a managed KMS where warranted. Define key ownership, access separation, cryptoperiod, backup, recovery, and destruction. Preserve required encrypted data recoverability until retention expires.
- Prevent secret disclosure in logs, traces, metrics, exception text, support bundles, recordings, screenshots, generated docs, and AI prompts. Redact before serialization; tokenizing in a log pipeline after ingestion is too late.
- Scan changes and repository history for likely secret patterns. If an actual credential is found, treat it as compromised: contain/revoke it through the authorized owner, replace dependent credentials, assess access, and review logs. Removing the line or rewriting local history is not revocation and must not be done without explicit authorization.
- Use synthetic credentials in tests; never use production secrets or real customer data. Development secrets must be isolated and low privilege.
- Secret exception files and scanner allowlists MUST be narrow, justified, reviewed, and expire. Do not create blanket path exclusions for convenience.

## Applicability and limitations

Use managed secret storage for persistent sensitive credentials and key material. Public identifiers and non-sensitive feature flags are configuration, not secrets. Encryption at rest does not prevent an authorized application identity or host administrator from reading a secret in use. A secret scanner detects patterns and known formats; it cannot guarantee that all credentials are found.

## Verification

Review IAM policy and access logs; scan source and history; inspect built artifacts/images and CI logs; test denied access, rotation, revocation, backup restore, and application behavior during secret-store unavailability. Use a secret-free local configuration path for demos and fail clearly on missing production configuration.

## References

Publication status and editions were checked on 2026-12-05.

- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html).
- [NIST SP 800-57 Part 1 Rev. 5, Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final).
- [CISA Secure by Design principles](https://www.cisa.gov/resources-tools/resources/secure-by-design).

## Last reviewed

2026-12-05
