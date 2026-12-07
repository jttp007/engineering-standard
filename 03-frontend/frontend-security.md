---
id: frontend.frontend-security
status: draft
owner: Frontend Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Frontend security

## Objective

Prevent the browser-side classes of vulnerability (script injection, request forgery, open redirects, data leakage, and supply-chain compromise) with layered defenses that are tested, not assumed.

## Scope

Covers output encoding and XSS, Content Security Policy, Trusted Types, CSRF, cookies and token storage, redirects, CORS from the client's view, third-party scripts, secrets in bundles, `postMessage`, framing, and dependency hygiene. Server-side controls are in [API security](../06-security/api-security.md), [authentication](../06-security/authentication.md), and [authorization](../06-security/authorization.md). The client is never a trust boundary: every check here complements, and never replaces, server enforcement.

## Engineering principles

- **Encode by default, opt out never.** Use framework templating that escapes output. Treat every raw-HTML API as dangerous.
- **Layer defenses.** Encoding prevents injection; CSP limits the damage of a missed case; Trusted Types constrains dangerous sinks.
- **The client is untrusted.** Anything in a bundle, local storage, or the DOM can be read and changed by the user.
- **Minimize third-party code.** Each script is a supply-chain dependency with full page privileges.

## Requirements

### Cross-site scripting (XSS)

- Render untrusted data as text. Use the framework's default binding (JSX expressions, Vue `{{ }}`, Angular interpolation, Svelte `{ }`).
- Ban the escape hatches unless reviewed: React `dangerouslySetInnerHTML`, Vue `v-html`, Angular `bypassSecurityTrust*` and `[innerHTML]` with untrusted input, Svelte `{@html}`, and direct `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, `new Function`, and string arguments to `setTimeout`.
- If rich text must be rendered, sanitize with a maintained library (DOMPurify) configured with an allow-list, at the point of rendering, and keep the sanitized result typed as trusted only where it is produced.
- Validate URLs before use in `href`, `src`, and `action`: allow only `https:`, `http:` (where required), `mailto:`, and `tel:`. `javascript:` and `data:` URLs from user input are rejected.
- Never build HTML, CSS, or script by string concatenation with user data. Encode for the context (HTML body, attribute, URL, JavaScript, CSS) it lands in.
- DOM XSS: treat `location`, `document.referrer`, `window.name`, `postMessage` data, and storage as untrusted sources.

### Content Security Policy

Set a policy by response header, not only by meta tag. A strong starting point for an app that serves its own scripts and styles:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'; upgrade-insecure-requests
```

- Avoid `'unsafe-inline'` and `'unsafe-eval'` for scripts. When inline scripts are unavoidable, use a per-response nonce or a hash with `'strict-dynamic'`; never a static nonce.
- Roll out with `Content-Security-Policy-Report-Only` and a reporting endpoint first, fix violations, then enforce.
- Keep `frame-ancestors` to control who may embed the page (this replaces `X-Frame-Options`, which may be kept for older clients).

### Trusted Types

Where the browser support policy allows (Chromium-based browsers today), enable `require-trusted-types-for 'script'` and a named `trusted-types` policy so that string-to-HTML sinks are blocked unless a reviewed policy created the value. Use it as defense in depth, never as the only control, and keep a feature-detected fallback for browsers without support.

### Request forgery (CSRF)

- Cookie-authenticated state-changing requests need a CSRF defense: `SameSite=Lax` or `Strict` cookies plus a synchronizer or double-submit token, and server-side `Origin` or `Fetch Metadata` (`Sec-Fetch-Site`) checks.
- State changes use `POST`, `PUT`, `PATCH`, or `DELETE`, never `GET`.
- Requests that carry a bearer token in an `Authorization` header are not exposed to classic CSRF, but are exposed to token theft by XSS; see below.

### Sessions, cookies, and tokens

- Store session identifiers in cookies with `HttpOnly`, `Secure`, `SameSite=Lax` (or `Strict`), and the narrowest `Path` and `Domain`. Prefer the `__Host-` prefix.
- Do not store access tokens, refresh tokens, or personal data in `localStorage` or `sessionStorage`; any XSS can read them. Prefer an HttpOnly session cookie or a backend-for-frontend that holds tokens server-side.
- Clear client caches, stores, and storage on sign-out. Do not put secrets, tokens, or personal data in URLs (they leak through history, logs, and `Referer`).
- Use `autocomplete` values (`current-password`, `new-password`, `one-time-code`) and allow password managers and paste; see [forms](forms-and-ui-states.md).

### Redirects and navigation

- Redirect targets that come from user input (`next`, `returnTo`, `redirect_uri`) must be validated with an allow-list or restricted to same-origin relative paths. The [example](../examples/frontend-a11y/README.md) implements and tests `safeRedirect`, which rejects absolute URLs, protocol-relative `//host`, backslash tricks, control characters, and `javascript:`.
- Add `rel="noopener"` to links that open new browsing contexts (modern browsers imply it for `target="_blank"`, but state it) and `rel="noreferrer"` where the referrer must not leak.
- Set `Referrer-Policy: strict-origin-when-cross-origin` or stricter.

### Third-party scripts and resources

- Keep a register of every third-party script, style, font, and iframe: owner, purpose, data shared, review date, and removal criteria.
- Prefer self-hosting pinned files. For third-party static files that must load from a CDN, use Subresource Integrity (`integrity` with `crossorigin="anonymous"`).
- Do not load tag managers, session replay, or A/B tools on pages with sensitive data (payments, credentials, health data) without a privacy and security review. Payment pages also need the script inventory, integrity, and change detection in [payment card security](../06-security/payment-card-security.md).
- Sandbox embedded content with `<iframe sandbox>` and the minimum permissions; restrict capabilities with `Permissions-Policy`.

### Secrets and configuration in bundles

- Anything bundled for the browser is public. Never include API secrets, private keys, or service credentials. Public client identifiers (such as a publishable key or an OAuth client ID) are acceptable when the provider documents them as public.
- Only expose environment variables to the client through the framework's explicit public prefix (for example `NEXT_PUBLIC_`, `VITE_`, `PUBLIC_`), and review that list; the [Vite guide](../14-technology-standards/frontend/vite.md) and its [tested example](../examples/frontend-vite/README.md) show a secret staying out of the bundle and a `VITE_`-prefixed value being published. Scan bundles and source maps in CI for secrets, and do not publish source maps with sensitive comments publicly unless intended.

### Cross-origin communication

- Call APIs over HTTPS. Configure CORS on the server with an explicit origin allow-list; never reflect arbitrary origins with credentials. `Access-Control-Allow-Origin: *` is for public, unauthenticated data only.
- With `postMessage`, always specify the exact target origin when sending, and verify `event.origin` and the message shape when receiving.
- Do not rely on CORS as an authorization mechanism.

### Framing and clickjacking

Deny embedding with `frame-ancestors 'none'` (or an explicit allow-list). Require re-authentication or step-up for sensitive actions.

### Framework and middleware pitfalls

- Do not rely on client-side route guards, hidden buttons, or framework middleware alone for authorization. Enforce it on the server for every request and in every data-access path.
- Keep frameworks patched. For example, CVE-2025-29927 allowed bypass of Next.js middleware checks through an internal header on affected versions; the lesson is to enforce authorization close to the data, not only in a gateway or middleware layer.
- Server Actions, API routes, and loaders are public HTTP endpoints. Authenticate, authorize, validate, and rate-limit each one.
- Do not pass secrets or whole database records from server components or loaders to client components; pass only the fields the client needs.

### Dependencies and supply chain

- Commit the lockfile, install with `npm ci` (or the equivalent), and pin CI actions to commit SHAs.
- Run `npm audit` (or an SCA tool) and an automated update service in CI; triage per [vulnerability management](../06-security/vulnerability-management.md).
- Review install scripts and new transitive dependencies. Prefer well-maintained packages with a clear owner, and remove unused ones.
- Use provenance and trusted publishing for packages you release.

## Recommended practices

- Add security headers at the edge or server for all responses: CSP, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Permissions-Policy`, `Strict-Transport-Security`, and `Cross-Origin-Opener-Policy` where compatible.
- Include XSS payloads, hostile URLs, and malformed query strings in your component and end-to-end tests.
- Log CSP violation reports and review them.

## Implementation examples

Escaping for HTML text and attributes (from the example app, tested with hostile input):

```js
export function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;").replaceAll("'", "&#39;");
}
```

The tests in the example drive a real browser to prove that a markup payload in the `name` parameter is displayed as text and never runs, that an attribute-injection attempt in the redirect target cannot add an event handler, that four open-redirect forms fall back to `/list`, and that an inline script without a nonce is blocked by CSP. See [`security.spec.mjs`](../examples/frontend-a11y/tests/e2e/security.spec.mjs).

## Anti-patterns

- `innerHTML` or `dangerouslySetInnerHTML` with unsanitized data.
- Tokens in `localStorage`; secrets in the bundle; sensitive data in URLs.
- A CSP containing `script-src 'unsafe-inline' *`, which provides no protection.
- Trusting `Origin`-less requests, reflecting any `Origin` with credentials, or `*` with credentials.
- Client-only authorization.
- Loading unreviewed third-party scripts on login and payment pages.
- Disabling a failing security test or lint rule instead of fixing the cause.
- Using `target="_blank"` links with user-supplied URLs without validation.

## Security considerations

This page is the security standard for the browser layer. Report security-relevant findings through [security testing](../06-security/security-testing.md) and the repository's security policy, not in public issues.

## Performance considerations

Strict CSP and self-hosted assets usually help caching and remove third-party round trips. Sanitizers and Trusted Types policies add small CPU cost; run them at render time on small inputs only, and not in hot loops.

## Testing requirements

- Unit tests for URL, redirect, and encoding helpers with hostile inputs.
- End-to-end tests asserting security headers, CSP blocking of inline script, and that injected markup is inert.
- Dependency audit and secret scan run in CI and fail on high severity findings unless a dated exception exists.
- A manual or automated pass with a CSP report-only policy before enforcement.

## AI agent instructions

Never generate code that writes untrusted data into `innerHTML` or an equivalent sink, stores tokens in web storage, or ships a secret in client code. Use the framework's escaping, validate every URL and redirect, and add or update a test for any security-relevant change. Do not weaken CSP, CORS, or cookie settings to make something work; explain the constraint and propose a safe alternative. Do not claim a fix is safe without a test that demonstrates it.

## Verification checklist

- [ ] No unreviewed raw-HTML sinks; rich text sanitized with an allow-list.
- [ ] CSP enforced by header without `unsafe-inline` or `unsafe-eval` for scripts; violations reported.
- [ ] Session cookies are `HttpOnly`, `Secure`, `SameSite`; no tokens in web storage; no secrets in bundles.
- [ ] CSRF defense on cookie-authenticated state changes.
- [ ] Redirect targets and URLs validated; `postMessage` origin checked.
- [ ] Third-party scripts registered, minimal, and integrity-checked where static.
- [ ] Authorization enforced on the server for every request.
- [ ] Lockfile committed, audit and secret scan in CI.

## References

- [OWASP Cheat Sheet: Cross Site Scripting Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html); checked 2026-12-07.
- [OWASP Cheat Sheet: Content Security Policy](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html).
- [OWASP Cheat Sheet: Cross-Site Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).
- [OWASP Cheat Sheet: DOM based XSS Prevention](https://cheatsheetseries.owasp.org/cheatsheets/DOM_based_XSS_Prevention_Cheat_Sheet.html).
- [MDN: Content Security Policy](https://developer.mozilla.org/docs/Web/HTTP/Guides/CSP) and [Trusted Types API](https://developer.mozilla.org/docs/Web/API/Trusted_Types_API).
- [MDN: Subresource Integrity](https://developer.mozilla.org/docs/Web/Security/Subresource_Integrity).
- [MDN: Using HTTP cookies](https://developer.mozilla.org/docs/Web/HTTP/Guides/Cookies).
- [Next.js: CVE-2025-29927 advisory](https://github.com/advisories/GHSA-f82v-jwr5-mffw).
- Executable evidence: [frontend examples](../examples/frontend-a11y/README.md).

## Last reviewed

2026-12-07
