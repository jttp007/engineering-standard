---
id: security.testing
status: draft
owner: Product Security and Quality Engineering
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Security testing and quality gates

## Objective

Choose security checks from the system's threats, exposure, data, and architecture. Tests and tools provide bounded evidence; none certifies an application as secure.

## Required verification model

- Derive tests from security requirements and threat models. Include unit and integration tests for authentication, authorization, tenant and property boundaries, validation, safe errors, rate/resource limits, session expiry/revocation, secrets redaction, and abuse-sensitive invariants. For significant controls, include a test that would fail if the control were removed.
- In pull requests, run deterministic lint/type checks, unit/contract tests, dependency lock validation, secret scanning, and SAST using maintained rules. Add IaC and container configuration scans only when those artifacts exist. Gate new high-confidence, exploitable findings for triage; documented exceptions are narrow, owned, time-bounded, and reviewed. Do not require every scanner alert to block without triage, and do not silently waive findings.
- On a cadence and before high-risk releases, add dependency advisory review, authenticated DAST against an isolated local/staging deployment, configuration review, and threat-driven manual testing. Verify the target is owned and explicitly authorized before active scanning. Never scan production or third-party systems as part of this standard without explicit authorization and a separate plan.
- Use software bills of materials (SBOMs), provenance, artifact and image scans when supply-chain risk, deployment format, or customer requirements justify them. An SBOM describes observed components; it is not proof of integrity or absence of vulnerabilities.
- Capture command, tool and rule/database versions, target commit/artifact, scope, exclusions, result, triage, and remediation evidence. Protect reports because they can contain source snippets, endpoints, paths, or vulnerability details.

## Tool selection and limitations

| Tool class | Useful for | Limits and where it fits |
| --- | --- | --- |
| Semgrep (SAST) | Code patterns, selected data flows, custom secure-coding rules; developer/PR feedback. | Rule- and language-dependent; can miss logic, framework, dynamic, generated, and authorization flaws; false positives need review. It does not replace tests, SCA, DAST, or design review. |
| Gitleaks (secret detection) | Secret-like strings in working tree and Git history; pre-commit/CI prevention and incident discovery. | Heuristics/patterns miss unknown formats and secrets stored elsewhere; findings require validation without printing the secret. Any real credential must be revoked. |
| Trivy (SCA, container, IaC, and secret scanning) | Dependency/image/package vulnerabilities, configuration missteps, and secrets in relevant artifacts; build/release gate. | Results depend on target discovery, database freshness, vendor/package matching, and enabled scanners; image scan requires an image. Not an application logic or access-control test. |
| OWASP ZAP (DAST) | Runtime HTTP behavior, passive findings, and active tests against an explicitly authorized local/staging target; release/cadence checks. | Only sees reachable paths and configured roles; authentication, crawling, API import, and stateful workflows need setup. Active scans can alter data or cause load. Do not target external/production systems without approval. |
| Dependency scanner (for example `pip-audit` for Python) | Maps locked package versions to published vulnerability advisories; PR and scheduled monitoring. | Advisory databases may lag or conflict with vendor backports; package presence does not prove reachability, and no advisory does not prove safety. Verify exact package, version, fixed release, and deployment. |
| Bandit/Ruff and framework tests | Fast Python-specific dangerous-call linting, quality checks, and executable behavior/negative authorization tests. | Bandit is rule-based and has limited context; Ruff is not a security assurance tool. Tests cover only modeled cases. Keep the controls close to the sample and run them locally/CI. |

For this repository's small local FastAPI example, focused pytest tests plus Ruff and Bandit are proportionate local gates. Dependency audit is appropriate against the exact lock when advisory metadata is available. Semgrep/Gitleaks/Trivy/ZAP are evaluated but should not all be installed or enabled just to increase scanner count; use them when repository languages, GitHub CI, container/IaC artifacts, and a managed isolated DAST target justify the operational cost.

## False-positive handling and gate policy

Reproduce a finding, identify the source/rule/version, inspect reachability and data flow, and record why it is exploitable, not applicable, or uncertain. A suppression must be minimal, reviewed, linked to evidence, and expire. If uncertainty is high-impact, escalate rather than suppress. Prefer fixing the underlying unsafe pattern. Scanner pass means only that the configured scanner reported no finding for its observed scope and rules.

## References

Publication status and editions were checked on 2026-12-05.

- [OWASP ASVS 5.0.0 (stable, published 2025-05-30)](https://asvs.owasp.org/) — use selected verification requirements, not a generic certification claim.
- [NIST SSDF SP 800-218 v1.1 Final](https://csrc.nist.gov/pubs/sp/800/218/final); [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/).
- [OWASP Semgrep guide](https://devguide.owasp.org/en/05-implementation/05-static-analysis/01-semgrep/), [Gitleaks](https://github.com/gitleaks/gitleaks), [Trivy](https://trivy.dev/docs/latest/), [OWASP ZAP](https://www.zaproxy.org/docs/), and [pip-audit](https://github.com/pypa/pip-audit).

## Last reviewed

2026-12-05
