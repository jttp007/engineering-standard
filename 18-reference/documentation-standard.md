---
id: docs.standard
status: current
owner: Documentation Maintainer
last_reviewed: 2026-12-05
next_review: 2027-12-05
---
# Documentation standard

## Objective

Keep standards discoverable, scoped, actionable, sourceable, and maintainable.

## Document metadata

Every substantive standard has YAML front matter containing:

    id: stable.unique.identifier
    status: current
    owner: accountable role
    last_reviewed: YYYY-MM-DD
    next_review: YYYY-MM-DD

Use a stable ID that is unique across the repository. Status values mean:

- **current:** reviewed and approved guidance that can be applied within its stated scope.
- **draft:** working material pending review; it is informative and not approved organizational policy.
- **deprecated:** superseded or unsafe guidance retained with a warning and replacement path.
- **retired:** historical material retained only when needed to explain prior decisions.

Templates and adapters do not need a standard ID. Assign a knowledgeable owner role, not a personal credential. Review dates must reflect actual review.

## Content structure

Use the following headings for substantial standards when appropriate; omit sections that genuinely do not apply and explain unusual omissions:

    Objective
    Scope
    Engineering Principles
    Requirements
    Recommended Practices
    Implementation Examples
    Anti-Patterns
    Security Considerations
    Performance Considerations
    Testing Requirements
    Production Considerations
    AI Agent Instructions
    Verification Checklist
    References
    Last reviewed

Short protocols, checklists, and foundational principles may use a concise form when the title, applicability, operational guidance, verification, and review date remain clear.

## Writing requirements

- Lead with the decision or action. Use one primary subject per page.
- Mark mandatory, recommended, context-dependent, optional, and experimental guidance distinctly.
- State applicability and decision criteria; do not present a preference as a universal requirement.
- Include safe examples and failure modes that make the advice testable.
- Define acronyms, use consistent terminology, link related standards, and avoid duplicating canonical rules.
- Prefer primary, maintained sources. Record the specific edition or version when advice depends on it.
- Do not copy large source passages. Summarize and link.

## Version and review lifecycle

For technology-specific pages, record version context and review date. Set a next review date based on change rate and risk, and also review on upstream major releases, security advisories, end-of-life notices, or changed obligations. If version applicability is unknown, say so rather than implying currency.

## AI agent instructions

Load the smallest relevant page. Preserve requirement semantics and references. When editing, update inbound navigation and status. Do not infer technical correctness from polished formatting or a recent date.

## References

- [Contributing standards](../CONTRIBUTING.md)
- [Validation and self-assessment](validation-and-self-assessment.md)

## Last reviewed

2026-12-05
