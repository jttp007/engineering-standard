---
id: docs.validation
status: current
owner: Repository Maintainer
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Validation and self-assessment

## Objective

Check repository integrity mechanically and assess coverage without inventing quality scores.

## Automated checks

Run scripts/validate_repository.py for offline checks. It applies core sections to domain standards and a complete technology coverage profile to every requested technology page. Run scripts/check_links.py --external when network access is available to probe remote references. The probe uses HEAD and retries with a range GET when HEAD is denied, unsupported, or returns 404; a confirmed GET 404 is an error. Access-denied and transient remote responses are warnings because they do not prove a reference is broken. These scripts do not verify source truth, legal compliance, code examples, or engineering correctness.

The validator exits nonzero when a required check fails. Fix failures or report a concrete reason and tracked issue; do not weaken rules to force a green result. Review warning output as well as failures.

## Measurable self-assessment

Report counts and samples, not an invented composite score:

- **Completeness:** requested topics implemented, in progress, planned, or absent, linked to PROGRESS.md.
- **Accuracy:** number of pages with current primary-source references and number past review date; verify sampled claims against those sources.
- **Usefulness:** inspect whether each sampled standard gives scope, decision criteria, example, verification, and failure modes.
- **Security coverage:** map lifecycle areas to concrete controls and identify unowned gaps.
- **Discoverability:** test task-routing paths from README/INDEX and record broken or ambiguous routes.
- **Technology coverage:** count requested technologies with reviewed pages and recorded version context.
- **Maintainability:** report duplicate IDs, broken internal links, stale metadata, duplicated normative rules, and unresolved conflicts.

For each measure publish numerator, denominator, evidence location, date, and caveat. Do not average unlike measures into a quality score.

## Phase exit review

Before marking a phase complete, inspect substantive guidance and references, run the validator, check topic routing, review security implications, and record known gaps and reviewer role. A structurally passing repository is not proof of technical completeness.

## AI agent instructions

Report actual output and unresolved findings. Never say “all standards validated” when only the script ran. Distinguish automated integrity checks from editorial and technical review.

## References

- [Documentation standard](documentation-standard.md)
- [Progress tracker](../PROGRESS.md)

## Last reviewed

2026-12-05
