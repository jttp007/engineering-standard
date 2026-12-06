---
id: frontend.baseline
status: draft
owner: Frontend Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Frontend engineering baseline

## Objective

Deliver accessible, responsive, secure interfaces with predictable states and measurable performance.

## Requirements

Use semantic HTML and native controls where suitable. Ensure keyboard operation, visible focus, accessible names, meaningful error announcements, contrast, and zoom/reflow behavior. Target WCAG 2.2 AA when applicable or the stricter governing requirement; automated accessibility tools supplement manual keyboard and assistive-technology review.

Design responsive layouts for content and input method, not named devices. Provide loading, empty, error, success, and disabled states. Validate forms on client for feedback and on server for authority. Preserve entered values after recoverable errors. Manage focus after navigation and modal transitions.

Choose local, URL, server, or global state based on lifetime and sharing. Keep derived state derived. Handle race conditions and cancellation on navigation. Render only as much JavaScript as product needs; select server-side rendering, static rendering, or client rendering based on freshness, personalization, SEO, latency, and privacy.

## Security

Treat browser input as untrusted. Use context-appropriate output encoding and framework-safe templating; do not insert raw HTML without a reviewed sanitizer. Prevent CSRF for cookie-authenticated state changes. Use secure cookies, restrictive Content Security Policy where feasible, safe redirect validation, and tightly scoped CORS. Never embed secrets in client bundles.

## Performance and compatibility

Set budgets from user journeys and representative devices. Measure Core Web Vitals and real-user impact; split and defer non-critical work, optimize image/media delivery, and minimize layout shifts. Support declared browser versions and test progressive enhancement for critical workflows where appropriate.

## AI agent instructions

Inspect the existing design system and component patterns. Check semantic structure, keyboard flow, narrow/wide layouts, validation, and all UI states. Do not add a component library without justification.

## References

- WCAG 2.2: https://www.w3.org/TR/WCAG22/
- Core Web Vitals: https://web.dev/articles/vitals
- MDN accessibility: https://developer.mozilla.org/docs/Web/Accessibility

## Last reviewed

2026-12-05
