---
id: security.api
status: draft
owner: Application Security Engineering
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# API security

## Objective

Secure HTTP, RPC, event, and webhook interfaces against unauthorized access, malformed input, resource exhaustion, and business-flow abuse. Protocol-specific behavior belongs in the API design and framework standards; this page defines security controls across them.

## Requirements

- Inventory routes, methods, versions, owners, audiences, data, authentication, authorization, and lifecycle. Remove undocumented/deprecated routes deliberately; an API catalog or OpenAPI file is not proof of enforcement.
- Use TLS for exposed APIs; reject cleartext at the trusted edge or redirect only where the protocol and credential handling permit it. Apply the organization-approved TLS profile. Configure security headers appropriate to browser-consumed responses; HSTS only on HTTPS hosts with a valid domain-wide rollout plan. CSP is primarily relevant when serving HTML, not JSON-only APIs. Set explicit CORS origins/methods/headers when browser cross-origin access is required; do not use wildcard origins with credentials.
- Require authentication and endpoint/function authorization as intended, and object/property authorization for each selected object and response field. Never put bearer tokens, API keys, or passwords in URLs. Scope tokens to audience, resource, action, and lifetime; avoid long-lived broadly privileged API keys.
- Parse requests against explicit schemas, allow only intended fields, reject unknown fields for security-sensitive writes, normalize once, and validate business invariants on the server. Enforce request body, nesting, string, array, pagination, query complexity, upload, and execution-time limits before expensive processing. Return 413, 415, 422, or 429 where appropriate. Apply per-identity and broader abuse controls at the gateway and service when needed.
- Use parameterized database queries and safe structured command/process APIs. Encode output for the destination context; JSON serialization does not make values safe when later embedded in HTML, SQL, shell, or another language.
- For SSRF-capable URL fetches, prefer a finite destination allowlist. If arbitrary external destinations are a business need, restrict schemes, reject userinfo/ambiguous IP forms, resolve and validate all A/AAAA results, block loopback/private/link-local/multicast/reserved and cloud metadata ranges, and ensure the HTTP client connects to the validated address while preserving TLS hostname verification. Disable redirects or revalidate every redirect hop; apply egress firewall policy as a second boundary. DNS lookup-then-connect without pinning is vulnerable to rebinding. Do not build this control from string suffix checks alone.
- For file uploads, enforce size and count limits, allowlist needed formats, inspect content/signature rather than trusting extension or client MIME type, generate server-side names, store outside executable web roots with least privilege, and scan/quarantine where risk warrants. Protect archive expansion from traversal, bombs, and excessive nesting. Re-encode active formats (for example images) only when the transformation is understood; antivirus is not a complete content-safety guarantee.
- Secure webhooks with TLS, per-endpoint secret or asymmetric signature, signature over the exact raw payload and relevant timestamp, constant-time comparison, bounded clock skew, replay/idempotency protection, key rotation, and size/time limits. A signature proves possession of a key, not that payload values are safe. For outbound webhooks, apply SSRF controls and bounded retries.
- Make side-effecting operations idempotent where retries are expected, bind idempotency keys to principal and operation, and protect sensitive business flows from automation or limit circumvention. Use transaction boundaries and concurrency controls for invariants.
- Define API compatibility, versioning, deprecation notice, support window, and removal owner. Do not silently change authorization, validation, or response semantics. Keep old and new routes under the same security policy during migration.
- Return a stable, documented error schema with a correlation identifier. Do not return stack traces, SQL errors, secret values, authorization internals, or raw validation inputs. Keep detailed diagnostics in access-controlled logs with redaction.

## OWASP API risk checklist

Use [OWASP API Security Top 10:2023](https://api-security.owasp.org/editions/2023/en/0x11-t10/) to prompt for: broken object authorization (API1), broken authentication (API2), broken object property authorization (API3), unrestricted resource consumption (API4), broken function authorization (API5), sensitive business-flow abuse (API6), SSRF (API7), misconfiguration (API8), inventory management (API9), and unsafe consumption of APIs (API10). It is an awareness taxonomy, not a complete requirements or test suite.

## Verification

Test every route and method against anonymous, least-privileged, wrong-tenant, privileged, expired, and malformed identities. Add schema fuzz/boundary cases, body limits, rate-limit behavior, pagination/query complexity, webhook replay/tamper, safe errors, CORS, headers, cache behavior, and business-invariant race tests. DAST and scanners supplement these tests and do not prove authorization completeness.

## References

Publication status and editions were checked on 2026-12-05.

- [OWASP API Security Top 10:2023](https://api-security.owasp.org/editions/2023/en/0x11-t10/), [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html), and [OWASP Webhook Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Webhook_Security_Cheat_Sheet.html).
- [OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) and [File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html).
- [RFC 9700 / BCP 240](https://www.rfc-editor.org/rfc/rfc9700.html); [RFC 9110, HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html); [RFC 9457, Problem Details](https://www.rfc-editor.org/rfc/rfc9457.html).

## Last reviewed

2026-12-05
