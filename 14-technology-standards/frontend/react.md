---
id: technology.frontend.react
status: draft
owner: Frontend Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# React

## Version context

Pin React, renderer, and build tool versions together; check official React upgrade notes and framework compatibility before adopting new APIs.

## Architecture and structure

Organize by user-facing feature and keep reusable design-system components separate from domain workflows. Use framework routing/rendering when already adopted; React itself does not prescribe application routing or data fetching.

## Conventions and dependencies

Use function components and hooks according to their rules. Keep state near its owner; derive values rather than synchronizing duplicate state. Add a state library only when cross-feature coordination warrants it. Lock dependencies and review browser/server compatibility.

## Security, testing, performance

Use JSX escaping; treat dangerouslySetInnerHTML as a reviewed security boundary with trusted sanitized content only. Test semantic interactions and keyboard flows, not component internals. Profile renders and bundle size before memoization. Cancel stale requests and avoid effects for derivable state.

## Deployment and anti-patterns

Deploy through the chosen supported renderer, with CSP and no client secrets. Avoid giant components, effect-driven state synchronization, unstable keys, and memoization without measurements.

## Production readiness

- [ ] Supported React and renderer pair is pinned
- [ ] Accessible states and user journeys are tested
- [ ] HTML injection and client data exposure are reviewed
- [ ] Bundle/render performance is measured on critical routes

## References

- React documentation: https://react.dev/learn

## Last reviewed

2026-12-05
