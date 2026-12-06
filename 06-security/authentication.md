---
id: security.authentication
status: draft
owner: Identity and Security Engineering
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Authentication and identity

## Objective

Establish identities and authenticate users, workloads, and services with assurance proportionate to the protected data and actions. This standard covers application authentication and federation; identity proofing and assurance obligations must be selected for the applicable jurisdiction and risk. It complements, rather than replaces, an identity provider's security profile.

## Requirements

- Prefer a maintained identity provider and standards-based federation over building an authentication server. For interactive browser and native clients, use OpenID Connect (OIDC) on OAuth 2.0 Authorization Code with PKCE (`S256`); validate redirect URIs exactly and bind `state`, `nonce`, and PKCE values to the browser transaction. Use the issuer-identification/mix-up mitigations in RFC 9207 or RFC 9700. Do not use the implicit flow or Resource Owner Password Credentials grant. Service clients use a grant and client-authentication method appropriate to their workload identity and threat model.
- Treat OAuth as delegated authorization; OIDC adds an identity layer. Validate ID tokens only as authentication assertions intended for the client, and validate access tokens only at the intended resource server. Do not use an ID token as an API access token.
- For JWTs, use a maintained JOSE library, fixed algorithm allowlist and token profile, trusted key sources, and required issuer, audience, subject, expiry, and purpose checks. Reject algorithm/key confusion, unsecured tokens, unexpected critical headers, unknown issuers, and tokens issued for another protocol purpose. Rotate signing keys with overlap, distribution, and compromise-recovery procedures. Prefer opaque reference tokens when centralized revocation or privacy outweighs stateless validation.
- Store passwords only with a unique salt and adaptive password hashing. Prefer Argon2id; OWASP's listed minimum is 19 MiB memory, 2 iterations, and parallelism 1. Benchmark a stronger setting on target capacity, account for login concurrency, and rehash after successful login when parameters change. Never use fast general-purpose hashes, reversible encryption, a shared salt, or a home-grown password scheme. Follow NIST SP 800-63B-4 and policy for length, compromised-password blocklists, throttling, and password manager support; do not impose arbitrary periodic changes without compromise or risk evidence.
- Offer MFA in proportion to risk and require phishing-resistant MFA for privileged access where the platform supports it. Prefer passkeys/WebAuthn or hardware-backed authenticators for high-value actions. Recovery must not be materially weaker than normal authentication; protect single-use recovery codes, bind recovery to the account, rate-limit attempts, notify the user, and revoke sessions/authenticators when recovery changes identity risk.
- Account enrollment and recovery must prevent enumeration where practical, verify control of the recovery channel, and provide a support path that resists social engineering. Do not use security questions as a secret factor.
- Protect sessions with unpredictable server-issued identifiers, rotation after authentication and privilege change, idle and absolute expiry based on risk, explicit logout/revocation, and CSRF defenses when cookies authenticate state-changing requests. Browser cookies MUST use `Secure`, `HttpOnly`, and a suitable `SameSite` value. Do not store long-lived bearer tokens in browser local storage. Never put tokens in URLs or logs.
- Rate-limit credential and recovery operations by account and abuse context without creating an easy denial-of-service against a victim. Use generic login failures and comparable timing; do not expose account existence.
- Use TLS for authentication and token flows. Do not silently downgrade or disable certificate verification. Keep authentication secrets out of source, client bundles, analytics, logs, support exports, and crash reports.

## Applicability and limitations

NIST SP 800-63B-4 is written for US federal digital identity systems; use it as a primary technical reference where applicable, not as a universal legal mandate. OAuth/OIDC profiles vary by client type and provider. Use the provider's current profile and RFC 9700 security guidance; do not infer that enabling OIDC alone configures a secure login. Password hashing parameters are minimums, not a universal cost target: benchmark latency, memory pressure, and denial-of-service exposure.

## Verification

Test unauthenticated and expired/revoked sessions, issuer/audience/signature/algorithm failures, replay and callback-state binding, MFA enrollment and recovery abuse, password reset invalidation, rate limits, session rotation, CSRF (for cookies), and secret-free logs. Use provider conformance and federation tests where relevant; a decoded JWT or successful login is not sufficient evidence.

## References

Publication status and editions were checked on 2026-12-05.

- [IETF RFC 9700 / BCP 240, OAuth 2.0 Security Best Current Practice (January 2025)](https://www.rfc-editor.org/rfc/rfc9700.html) — finalized BCP; Section 2.4 prohibits the password grant.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html) and [RFC 8725, JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html).
- [NIST SP 800-63B-4 (Final, July 2025)](https://csrc.nist.gov/pubs/sp/800/63/b/4/final) — federal digital identity scope.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), and [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

## Last reviewed

2026-12-05
