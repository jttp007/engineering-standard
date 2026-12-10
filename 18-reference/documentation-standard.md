---
id: docs.standard
status: current
owner: Documentation Maintainer
last_reviewed: 2026-12-08
next_review: 2027-06-08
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
    Evidence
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
- State applicability and decision criteria; do not present a preference as a universal requirement.
- Include safe examples and failure modes that make the advice testable.
- Define acronyms, use consistent terminology, link related standards, and avoid duplicating canonical rules.
- Do not copy large source passages. Summarize and link.

## Normative language

The section a sentence is in sets its level, so plain imperative prose can carry requirements without capital letters:

| Level | Where it goes | How it reads |
| --- | --- | --- |
| Mandatory | Requirements, Testing requirements, Verification checklist | Imperative ("Set a timeout on every outbound call") or MUST, MUST NOT. |
| Recommended | Recommended practices | "Prefer", "use … where", or SHOULD. Never MUST, SHALL or REQUIRED. |
| Context-dependent | Either section | Name the condition first: "When a service has more than one writer, …". |
| Optional or experimental | Either section | Say so: "Optional:", "Experimental, not yet tested here:". |

Uppercase keywords (MUST, SHOULD, MAY and the others in BCP 14) carry the meanings of RFC 2119 as narrowed by RFC 8174: only the uppercase forms are keywords. Use them sparingly, for emphasis in a requirement or where a page is read alongside an RFC. Do not mix levels in one sentence. A mandatory keyword in Recommended practices is an error that `scripts/doc_report.py` reports.

## Sources and claims

- Prefer primary, maintained sources: specifications, official documentation, release notes, advisories, and the package registry.
- Record in each References entry either the date it was checked (`checked 2026-12-08`) or the edition or version it describes (`RFC 9110`, `version 13.7.0 tested`). A claim that depends on a version names it in the text as well.
- When a claim comes from a test in this repository rather than a source, link the example and say what was run. When a source and a test disagree, say so and say which one the guidance follows.
- Do not cite a source you have not opened. Mark a claim you could not verify as unverified.

## Evidence

A page backed by an executable example has an Evidence section after Implementation examples. It states:

- what ran (the example, its test files, how many test cases) and where (CI or local);
- the date, and the versions of runtimes, tools and libraries;
- the results that support the page's rules, as numbers taken from tool output;
- what writing the tests found, including rules that changed because of it;
- the deliberate-bug result: how many deliberate bugs were run, how many the first run caught, and what the survivors led to;
- the limits: what the example does not exercise.

The numbers in the page, the example README and the trackers must match the runner's output. Two drifts in this repository show why: an example README reported 20 tests where the runner counted 15, and another described Lighthouse runs as desktop while the settings were mobile.

A worked example of an Evidence section:

```markdown
## Evidence

[`examples/frontend-performance`](../examples/frontend-performance/README.md) measures a
good page and pages with one known problem each; 15 tests run in CI. On 2026-12-08 with
Lighthouse 13.7.0 and web-vitals 6.2.3 on Chromium build 1243:

- A late image without dimensions gave CLS above 0.1; with width and height, under 0.01.
- Of 15 deliberate bugs, the first run caught 13; the two survivors led to new tests.

These are lab measurements; there is no field data.
```

## Review

- A reviewer checks each substantive claim against its cited source or its test, and records the outcome, role and date in the pull request or the page's `last_reviewed` front matter. A passing validator is not a review.
- A page moves from `draft` to `current` only after that review. Changing the review date without reviewing is not allowed.
- Review the Evidence section by re-running the example, or by reading the CI run for the commit it names.

## Measures

`python scripts/doc_report.py` reports, for the standards pages: Evidence sections and links to tested examples; References entries with a checked date, and with only an edition or version; uppercase BCP 14 keywords outside code; and pages past `next_review`. It fails only on concrete errors: a mandatory keyword in Recommended practices, an example README that names a missing script or file, or a technology catalog row that disagrees with the guide's front matter, its tracker row or the examples it links. On 2026-12-08, after this revision, it reported for 134 pages: 6 with an Evidence section and 87 linking to a tested example; 79 of the 113 pages with References had at least one dated entry; 202 of 688 entries had a checked date and 76 more an edition or version; 26 pages used uppercase keywords; none was past review; and there were no errors. Nine tests in `scripts/tests/test_doc_report.py` cover the measures and checks. Report these as counts with their date, not as a score.

## Version and review lifecycle

For technology-specific pages, record version context and review date. Set a next review date based on change rate and risk, and also review on upstream major releases, security advisories, end-of-life notices, or changed obligations. If version applicability is unknown, say so rather than implying currency.

## AI agent instructions

Load the smallest relevant page. Preserve requirement semantics and references. When editing, update inbound navigation and status. Do not infer technical correctness from polished formatting or a recent date. Put a rule in the section that matches its level, date every source you check, and copy numbers from tool output. Run `scripts/validate_repository.py` and `scripts/doc_report.py` and report their output.

## References

- [Contributing standards](../CONTRIBUTING.md)
- [Validation and self-assessment](validation-and-self-assessment.md)
- [Project documentation](../02-development/documentation-standard.md)
- [RFC 2119](https://www.rfc-editor.org/rfc/rfc2119) and [RFC 8174](https://www.rfc-editor.org/rfc/rfc8174) (BCP 14): requirement keywords and their uppercase-only meaning; checked 2026-12-08.

## Last reviewed

2026-12-08
