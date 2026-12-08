---
id: docs.validation
status: current
owner: Repository Maintainer
last_reviewed: 2026-12-08
next_review: 2027-06-08
---
# Validation and self-assessment

## Objective

Check repository integrity mechanically and assess coverage without inventing quality scores.

## Automated checks

| Command | What it checks | Runs in CI |
| --- | --- | --- |
| `python scripts/validate_repository.py` | Required root files, folders, standards, technology pages and example files; front matter (fields, id format and uniqueness, status, ISO dates in order and not in the future, a named owner); a level-one title; required sections for domain standards, technology pages and templates; internal links and anchors; malformed external URLs; canonical technology names. | Yes, on Python 3.10 |
| `python scripts/validate_structure.py` | The structure, metadata and section checks only. | Yes |
| `python scripts/check_links.py` | Internal links and anchors. With `--external`, also requests every remote URL. | Internal only |
| `python scripts/doc_report.py` | Documentation measures (evidence, dated references, uppercase keywords, overdue reviews), and fails when an example README names a missing script or file, a Recommended practices section uses a mandatory keyword, or the technology catalog disagrees with its guides. See the [documentation standard](documentation-standard.md#measures). | Yes |
| `python -m unittest discover -s scripts/tests` | Fixture tests for the validators, the remote probe and the documentation report. | Yes, before the validators |

The validators use only the Python standard library and support Python 3.10 and newer. Each exits nonzero when a check fails. Fix failures or report a concrete reason and tracked issue; do not weaken rules to force a green result. Review warning output as well as failures.

The remote probe sends `HEAD` and retries with a one-byte range `GET` when `HEAD` returns 403, 404, 405 or 501, because some servers answer `HEAD` differently. A confirmed status such as 404 or 410 is an error. Access denied (401, 403), rate limiting (429), server errors (5xx), timeouts and refused connections are warnings: they do not prove a reference is broken. Redirects are followed.

These scripts do not verify source truth, legal compliance, code examples, or engineering correctness. Examples are verified by their own tests in CI, not by the validators.

### What the parsers understand

The validators are deliberately small and read a subset of Markdown and YAML. The fixture tests pin down each behaviour below, including the limits.

- **Front matter** is flat `key: value` lines between `---` markers. Quotes around a value are removed. An inline `# comment` stays part of the value, so `status: draft # note` fails. Lists, nested keys and multi-line values are not supported. CRLF line endings are accepted.
- **Fenced code blocks** (three or more backticks or tildes, closed by the same character at least as long) are skipped when finding headings and links. A shell comment such as `# Objective` inside a fence does not satisfy a required section, and a sample link inside a fence is not checked. Before 2026-12-08 they were not skipped, and 12 lines inside fences in this repository were being read as headings.
- **Anchors** follow GitHub's rules as used here: lowercase, punctuation other than `-` and `_` removed, spaces to `-`, `-1`, `-2` for repeats, Unicode letters kept. A link fragment matches without regard to case.
- **Links** are inline links (text in square brackets followed by the target in parentheses), with an optional title; images are skipped. Reference-style links are not checked. Link syntax inside inline code is checked as if it were a link, so this page describes the syntax in words: written as code, it failed the validator.
- **External URLs** are checked for form offline and for reachability only with `--external`.

## Evidence

On 2026-12-08, `scripts/tests` had 34 tests: 24 fixture tests that write small pages into a temporary folder and run each check on them (good input passes, each kind of bad input gives its exact message, and each limit above behaves as documented), one test that the repository itself passes, 8 tests that run the remote probe against a local HTTP server with fixed answers for each status, a redirect, a slow response, and a closed port, and one for collecting remote URLs. They pass on Python 3.11, 3.12 and 3.13 locally and on 3.10 in CI. Twenty-seven deliberate bugs were put into the two scripts; the first run caught 25, and the two survivors (a backtick fence closed by tildes, and a case-sensitive fragment match) led to two new tests that catch them.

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

When a validator changes, add or update a fixture test that fails without the change, and run the deliberate-bug check: a rule that no test can break is not tested.

## AI agent instructions

Report actual output and unresolved findings. Never say “all standards validated” when only the script ran. Distinguish automated integrity checks from editorial and technical review. Do not rely on a check for something the parser does not read (for example, reference-style links); check those by hand or extend the parser with a test.

## References

- [Documentation standard](documentation-standard.md)
- [Progress tracker](../PROGRESS.md)
- [CommonMark 0.31.2: fenced code blocks](https://spec.commonmark.org/0.31.2/#fenced-code-blocks); checked 2026-12-08.
- [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (HEAD, range requests, status codes).
- [Python `unittest`](https://docs.python.org/3/library/unittest.html).

## Last reviewed

2026-12-08
