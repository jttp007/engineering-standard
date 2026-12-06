---
id: security.authorization
status: draft
owner: Security Engineering
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Authorization and access control

## Objective

Make a server-side permit or deny decision for every protected action against the actual subject, action, object, and relevant context. Authentication proves an identity; it does not grant access by itself.

## Requirements

- Define named permissions and protected actions before assigning them to roles. Default to deny. Enforce authorization on every request and at the resource boundary; client-side controls and hidden UI elements are usability only.
- Use role-based access control (RBAC) when permissions map to stable job functions. Keep roles few and composable, separate privileged duties, prevent users from granting themselves roles, and audit grants/removals. Avoid role names or client-supplied claims as the sole policy source when authorization can change before token expiry.
- Use attribute-based access control (ABAC) when subject, resource, action, tenant, relationship, or environmental attributes determine access. Define authoritative attribute sources, freshness, missing/invalid-value behavior, policy ownership, and evaluation order. Missing policy inputs, errors, and timeouts MUST fail closed for affected protected operations.
- Enforce object-level authorization on every read, update, delete, export, and relationship traversal using the authenticated principal and server-derived tenant/ownership context. Scope the query itself where practical (for example, `WHERE tenant_id = ? AND object_id = ?`) to reduce check-then-use mistakes. Never trust a tenant, owner, role, or permission from a request body or URL without binding it to authenticated server state.
- Enforce function-level authorization separately from object access. Administrative endpoints and methods require explicit permissions. Check property-level access to prevent mass assignment and unauthorized disclosure of hidden fields.
- Model multi-tenant isolation at the data-access boundary. Carry tenant context from verified identity, include it in repository queries and cache keys, and check background jobs, exports, search, files, analytics, and support paths. Add database row-level controls as defense in depth when the engine supports them; they do not replace application identity and policy checks.
- Return 404 for cross-tenant objects when hiding existence is an explicit policy; otherwise return a consistent 403. Use 401 for absent/invalid credentials. Avoid observable differences in body, timing, or side effects that undermine the chosen concealment policy.
- Check authorization again for queued or delayed operations at execution time, or capture a narrowly scoped, auditable authorization decision with defined expiry. Revoke or re-evaluate grants when roles, memberships, or resource ownership change.
- Require separate, explicit controls for sensitive business flows such as transfers, invitation issuance, bulk export, destructive operations, and privilege grants: limits, idempotency, step-up authentication where warranted, approval separation, and immutable audit evidence.
- Keep policy decisions observable without logging secrets or unnecessary personal data. Record subject, action, resource reference, outcome, policy version/reason code, and correlation context at a level appropriate to privacy and audit requirements.

## Applicability and limitations

RBAC is simpler for stable coarse-grained permissions; ABAC can express context but creates policy and attribute complexity. Hybrid models are common. A centralized policy decision service can improve consistency but adds availability, freshness, and trust dependencies; the enforcing service remains responsible for denying on invalid decisions. Database row-level security depends on correct connection/session context and pool cleanup.

## Verification

Create an authorization matrix across role, action, object, tenant, and property. Exercise each allowed path and negative case, including guessed identifiers, alternate HTTP methods, batch/export/search/background paths, stale membership, missing policy attributes, policy-service outage, cache contamination, and concurrent ownership changes. Include direct endpoint tests rather than UI-only tests.

## References

Publication status and editions were checked on 2026-12-05.

- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — deny-by-default and validate each request.
- [OWASP API Security Top 10:2023](https://api-security.owasp.org/editions/2023/en/0x11-t10/) — API1 BOLA, API3 property-level, API5 function-level authorization.
- [NIST SP 800-162, ABAC Definition and Considerations (Final, updated 2019)](https://csrc.nist.gov/pubs/sp/800/162/upd2/final).
- [OWASP Authorization Patterns Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Patterns_Cheat_Sheet.html).

## Last reviewed

2026-12-05
