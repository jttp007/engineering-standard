# Contributing standards

## Purpose and authority

This repository contains reusable engineering guidance. It is not a substitute for legal advice, a threat model, a product requirement, or an organization's approved control set. Standards must explain their scope and the evidence that would show conformance.

The precedence hierarchy is defined in README.md. The hierarchy resolves conflicts; it does not erase them. Record consequential conflicts and their resolution in the relevant decision record or change review.

## Propose a change

Every proposal should state:

1. The user or engineering problem and affected audience.
2. Scope, applicability, risk, and whether the text is mandatory, recommended, context-dependent, optional, or experimental.
3. The proposed rule, decision criteria, practical example, failure mode, and verification method.
4. Authoritative evidence, publication version/date, and what would cause the guidance to be reviewed.
5. Affected pages, links, technology versions, compatibility implications, and migration path if a recommendation changes.

Do not add a standard solely to repeat a preference. If guidance differs by language, framework, workload, or threat model, state those conditions.

## Review and approval

Review for technical correctness, security impact, clarity, implementability, bias toward unnecessary complexity, source quality, and conflicts with existing pages. High-impact security or data-integrity changes need a reviewer competent in that subject.

The proposer runs scripts/validate_repository.py and reports the output. Reviewers independently inspect substantive changes and source claims. The validator is necessary for mechanical quality but cannot approve technical content. Record unresolved objections and the decision owner.

## Freshness and ownership

Each substantial standard carries a stable document ID, status, owner role, and last-reviewed date. Set a next-review trigger or interval when advice is version-sensitive or risk-sensitive. The maintainer checks official sources before keeping a fast-changing recommendation current. Do not imply that a date proves the page was reviewed unless it was.

## Conflicts and exceptions

Open an issue or change proposal identifying both conflicting requirements, their authority, safety consequences, and a suggested resolution. Use the hierarchy in README.md. For a project-specific exception, record scope, rationale, risks, compensating controls, owner, approval, and expiry/review date in that project; do not weaken the universal library without review.

## Deprecation and retirement

Mark stale or unsafe guidance as deprecated, explain the risk and replacement, and preserve a migration path where possible. Remove it only after checking inbound links and recording why historical advice no longer applies. A deprecated rule must not appear as a current recommendation.

## Writing

Use the template in 18-reference/documentation-standard.md where it helps. Keep one primary subject per page. Define acronyms on first use, use stable links, avoid unverifiable claims, and give practical examples with safe fictional data. See the [standard template](17-templates/technical-specification.md).

## Release discipline

For a material change, update INDEX.md and PROGRESS.md and, when affected, QUALITY_ASSESSMENT.md and REVIEW_TRACKER.md. Update CHANGELOG.md, run validation, inspect the complete and staged diffs, check for secrets, and include evidence and remaining gaps in the handoff. Stage only files related to the reviewed batch. Create a Conventional Commit after meaningful, independently verified work only when authorized; never rewrite history or push without separate authorization.

Use Semantic Versioning for published releases:

- **MAJOR** for breaking changes to the standards framework or agent instruction contract.
- **MINOR** for new engineering capabilities, domains, or substantial standards.
- **PATCH** for non-breaking corrections and clarifications.

Keep an `Unreleased` section in CHANGELOG.md and explain breaking normative changes. Do not assign a stable release version until the release acceptance criteria in QUALITY_ASSESSMENT.md are met. A commit is not itself a release.
