# Repository progress

This tracker distinguishes implemented standards from planned scope. Completion requires both substantive documents and the phase gate evidence below; a directory or filename alone does not count as coverage.

## Phase status

| Phase | Scope | Status | Exit evidence |
| --- | --- | --- | --- |
| 1. Foundations | Repository architecture, principles, agent protocols, documentation standards, governance, templates, initial validation | Complete | Core docs exist and structural checks pass; substantive accuracy and source review are tracked separately and are not implied by this phase |
| 2. Core engineering | Architecture, development, backend, frontend, database standards | In progress | Domain requirements, decision criteria, examples, verification guidance, and cross-links are reviewed |
| 3. Secure delivery | Security, networking, DevOps, infrastructure, cloud | In progress | Security guidance and source editions improved; worked threat model, local app, negative tests, and selected tool evidence recorded; independent review remains before any security approval |
| 4. Quality and operations | Testing, quality, performance, scaling, reliability, SRE | In progress | Verification strategies and operational response guidance cover the lifecycle |
| 5. Technology standards | Requested languages, frameworks, databases, and infrastructure tools | In progress | All requested technology pages exist; technical/source review and consistency review remain |
| 6. Automation and governance | Link/structure/metadata validation, navigation, review lifecycle, self-assessment | Complete | Structural validator, navigation, audit status definitions, quality assessment, document tracker, changelog, and maintenance policy are present; technical verification remains separate |
| 7. Comprehensive review | Consistency, security, completeness, accuracy, discoverability | In progress | Initial 87-page audit plus current 110-page tracker are recorded; current review counts are 26 needs research, 35 needs improvement, 49 ready for validation, and 0 validated; architecture, backend, and technology peer review remains |

## Implemented in this baseline

- Root README, portable AGENTS.md, and concise Claude Code and Codex adapters.
- Discoverable task routing and library index.
- Independent quality assessment and document-level review tracker; no page is marked validated by this audit.
- Maintenance guidance for SemVer, changelog, authorized Conventional Commits, staged-diff review, and preserving unrelated work.
- README and agent-protocol hierarchy clarified so repository guidance cannot override platform/system/developer instructions or tool permission boundaries.
- Universal priority rules and normative language.
- Twenty engineering principles with explanation, applicability, examples, common failure modes, and agent enforcement.
- Task protocols, foundational lifecycle standards, templates, checklists, governance, references, and an offline structural validator.
- Domain baselines and all requested language, frontend, backend, database, and infrastructure pages are present as drafts, pending substantive technical review and approval.
- Phase 2D backend/API implementation batch added five focused backend standards for architecture/lifecycle, API contracts, data integration, background processing, and observability. It covers the listed fundamentals, API patterns, security cross-links, transaction/queue reliability, performance, and telemetry concerns; pages remain drafts pending independent technical review.
- The FastAPI reference now demonstrates a tenant-scoped REST API, checked-in OpenAPI description, transactional idempotency, durable job acceptance/completion, structured request/worker logs with W3C trace-context correlation, and a sample HMAC webhook receiver with replay protection. Positive and negative tests cover each scenario; the SQLite worker and correlation-only tracing limitations are explicit.
- The requested backend technology guides now map to the shared backend standards. Current lifecycle/source statements for Node.js, Python, Django, PHP, Laravel, Go, Java, .NET, Spring Boot, TypeScript runtime type erasure, Express, NestJS, FastAPI, and ASP.NET middleware were checked against official sources on 2026-12-06; the source date does not imply guide approval.
- Phase 2E database batch split the database baseline into an entry page plus seven focused standards (data modeling and integrity, transactions and concurrency, indexing and query performance, migrations and schema evolution, replication/partitioning/sharding, backup/recovery/retention, caching and Redis) and rewrote the PostgreSQL, MySQL, SQLite, MongoDB, and Redis guides with current version context, production readiness checklists, and tested examples. Version and lifecycle statements were checked against official sources on 2026-12-07. Pages remain drafts pending independent review.
- `examples/database-engines` provides 38 tests against throwaway PostgreSQL 19.0, MySQL 9.7.4, MongoDB 9.0.8, and Redis 8.12.1 containers and bundled SQLite 3.53.1, including a test that executes the SQL published in the data pages.
- Architecture principles and a 16-profile style catalog distinguish useful boundaries from over-application; the catalog explicitly rejects microservices as a default. Architecture guidance remains draft pending review.
- Strategic and tactical DDD guidance now separates bounded contexts from deployment units and includes an appointment-booking boundary example; distributed-systems guidance covers consistency, CAP limits, delivery scope, sagas/outbox, time, consensus, and operational failure consequences.
- System design now has a repeatable requirements-to-verification workflow and a transparent traffic/storage sizing example; API/integration guidance compares HTTP, GraphQL, gRPC, webhooks, and messaging; reference architectures show a tenant-aware modular monolith and an asynchronous multi-service order workflow.
- ADR requirements and template now require explicit context, problem, constraints, alternatives, decision, advantages/disadvantages, security, operations, performance, cost, consequences, and status; the architecture checklist defines severity and finding disposition; the architecture agent protocol has 12 required steps. The revised checklist and ADR template are draft pending independent review.
- Post-audit external link checking probed 129 unique URLs; none were identified as broken and one host did not permit verification.
- Security follow-on added six standards and strengthened secure coding, database, infrastructure, threat modeling, incident response, API design, and FastAPI guidance. OWASP Top 10:2025, API Top 10:2023, ASVS 5.0.0 stable, NIST SSDF 1.1 final versus v1.2 draft, NIST SP 800-63-4/63B-4 final, RFC 9700, NIST ABAC SP 800-162, and selected OWASP/CISA guidance were checked against their primary sources on 2026-12-05.
- The local-only FastAPI + SQLite sample, fictional worked threat model, 15 negative/behavior tests, and selected tool results are recorded. These provide evidence for this sample only; security guidance remains draft pending independent review.
- The AI security-review protocol now requires ten explicit checks and the checklist covers the same review dimensions, human authorization boundaries, and honest risk reporting.
- The app uses a local first-party demo login and opaque short-lived sessions; it does not implement OAuth/OIDC, MFA, recovery, cloud IAM, or production controls. It is not a production template or security certification.
- 2026-12-05 security documentation batch `python scripts/validate_repository.py` — PASS, 93 standards pages; `python scripts/validate_structure.py` — PASS; `python scripts/check_links.py` — PASS.
- 2026-12-05 external reference check — 170 URLs, 0 confirmed broken, 5 not verified (four CISA hosts denied automated verification; one Bash manual URL timed out). These results verify reachability only, not source meaning or technical correctness.
- 2026-12-06 architecture principles/styles batch — `python scripts/validate_repository.py` PASS, 95 standards pages; `python scripts/validate_structure.py` PASS; `python scripts/check_links.py` PASS; `python scripts/check_links.py --external` PASS, 186 references checked, 0 broken, 7 not verified (MySQL support/docs and CISA hosts denied verification). Remote checks establish reachability only.
- 2026-12-06 DDD/distributed-systems batch — `python scripts/validate_repository.py` PASS, 97 standards pages; `python scripts/validate_structure.py` PASS; `python scripts/check_links.py` PASS; `python scripts/check_links.py --external` PASS, 193 references checked, 0 broken, 7 not verified (MySQL support/docs and CISA hosts denied verification). Remote checks establish reachability only.
- 2026-12-06 system design/API/reference architecture batch — `python scripts/validate_repository.py` PASS, 99 standards pages; `python scripts/validate_structure.py` PASS; `python scripts/check_links.py` PASS; `python scripts/check_links.py --external` PASS, 206 references checked, 0 broken, 7 not verified (MySQL support/docs and CISA hosts denied verification). The cited OpenAPI, GraphQL, gRPC, Protobuf, CloudEvents, Pact, HTTP, and architecture-framework sources were directly inspected on 2026-12-06; remote link results establish availability only.
- 2026-12-06 ADR/checklist/agent-protocol batch — `python scripts/validate_repository.py` PASS, 100 standards pages; `python scripts/validate_structure.py` PASS; `python scripts/check_links.py` PASS; `python scripts/check_links.py --external` PASS, 207 references checked, 0 broken, 17 not verified (MySQL/CISA hosts denied verification; NIST publication URLs timed out or did not permit automated verification). The protocol count (12), ADR required headings, and severity/checklist content were inspected; ADR community and Nygard source pages were directly inspected. No standards were promoted to VALIDATED; security review status is unchanged.
- 2026-12-06 Phase 2D backend/API batch — `examples/secure-fastapi/scripts/check.ps1` PASS: 30 pytest cases, Ruff format/lint, Bandit, pip-audit (no known vulnerabilities), and `pip check` (no broken requirements). The local sample uses Python 3.14.3 and pinned dependencies; it does not establish production security, distributed queue guarantees, or OpenTelemetry export.

- 2026-12-07 CI gate — `.github/workflows/validate.yml` runs the repository validators (Python 3.10) and the FastAPI example checks (Python 3.14: pytest, Ruff, Bandit, pip-audit, `pip check`) on pushes to `main`, pull requests, and manual dispatch. Actions are pinned to full commit SHAs with read-only `contents` permission. The example job was rehearsed locally on Linux with Python 3.14.6 (30 passed, all checks clean); the workflow has not yet run on GitHub.

- 2026-12-07 Phase 2E database checks — `examples/database-engines`: 38 passed (Python 3.14.6, Linux container, Docker engines started by `scripts/engines.sh`), Ruff format and lint clean; three consecutive reruns passed. Repository validators: see the Phase 2E entry under Validation evidence.

## Coverage gaps

- Claim-by-claim technical/source verification and worked examples remain incomplete across the domain and technology library. All 36 technology guides remain drafts; the shared FastAPI reference is not a substitute for framework-specific executable examples or source-based peer review.
- Database examples are single-node: replication lag, failover, PITR, physical backups, poolers, partition pruning, and sharding are documented but not exercised. The `languages/sql.md` guide was not part of Phase 2E and still needs dialect-specific examples.
- The backend worker example uses one SQLite database and one bounded one-shot worker; retry exhaustion, distributed leases, dead-letter operations, schedules, and broker delivery guarantees require a named production queue implementation.
- The sample implements W3C trace-context correlation in structured logs, not OpenTelemetry SDK spans, exporters, metrics, or a complete distributed trace. The webhook signature format is sample-specific; a real integration must follow its provider's current signed-message contract.
- A competent reviewer/evidence record for the 27 pages currently marked `current` in front matter; repository status and audit status remain separate.
- Deeper service-specific cloud-provider and deployment guidance, client-level agent instruction tests, and validator test fixtures; current validation scripts use regex and a limited YAML/Markdown subset.
- Current security docs remain draft pending qualified review. The demo cannot prove production federation, MFA/recovery, cloud/cluster controls, distributed/high-availability rate limits, privacy/legal obligations, or incident SLAs.

## Validation evidence

Record the command, date, result, and remaining issues after each phase. Do not turn “not checked” into “passed.”

- 2026-12-05 post-audit `python scripts/validate_repository.py` — PASS; all 87 standards pages checked, including repository metadata, required sections, structure, and links covered by the validator.
- 2026-12-05 post-audit `python scripts/validate_structure.py` — PASS; `python scripts/check_links.py` — PASS.
- 2026-12-05 post-audit `python scripts/check_links.py --external` — PASS; 129 unique URLs probed, 0 identified broken, 1 not verified because the CISA host denied automated verification.
- 2026-12-05 credential-pattern scan — 104 repository files scanned, 0 high-confidence matches; pattern scanning is not proof that secrets are absent.
- 2026-12-06 `examples/secure-fastapi/scripts/check.ps1` — PASS: 15 pytest cases; Ruff formatting/lint; Bandit; pip-audit (no known vulnerabilities after upgrading setuptools to 84.2.1); and `pip check`. The environment used Python 3.14.3.
- 2026-12-06 Phase 2D example checkpoint `examples/secure-fastapi/scripts/check.ps1` — PASS: 30 pytest cases, 8 files formatted, Ruff lint passed, Bandit passed, pip-audit reported no known vulnerabilities, and `pip check` reported no broken requirements. The sample's OpenAPI contract equality check passed. No external or production endpoint was used.
- 2026-12-06 Phase 2D repository checks — `python scripts/validate_repository.py` PASS, 103 standards pages; `python scripts/validate_structure.py` PASS; `python scripts/check_links.py` PASS; `python scripts/check_links.py --external` PASS, 227 references checked, 0 broken, 7 not verified (CISA and MySQL hosts denied automated verification). Remote checks establish reachability only, not source meaning or technical correctness.
- 2026-12-06 local Uvicorn smoke — PASS: loopback-only unauthenticated request returned 401 with request ID and `Cache-Control: no-store`; process and temporary database were removed afterward. No external or production endpoint was tested.
- 2026-12-06 security-batch checkpoint `python scripts/validate_repository.py` — PASS, 93 standards pages; `python scripts/validate_structure.py` — PASS; `python scripts/check_links.py` — PASS (internal links; external checks not rerun in that batch).
- Repository validators establish structural and link evidence only; they do not establish technical correctness or validate security correctness.
