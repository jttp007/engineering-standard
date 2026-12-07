# Engineering Standards Quality Assessment

**Audit date:** 2026-12-05

**Initial audit scope:** the 87-page standards library, eight repository instruction/navigation files, the LICENSE, and all three validation scripts. Follow-on security, architecture, Phase 2D backend, and Phase 2E database batches bring the current standards inventory to 110.

**Latest implementation checkpoint:** Phase 2E database standards, rewritten engine guides, and executable database examples were added on 2026-12-07, after Phase 2D backend/API work on 2026-12-06. They remain drafts pending independent technical review.

**Purpose:** establish evidence-based review state and a small-batch technical improvement plan. This is an audit, not an approval of draft standards.

## Executive summary

At the initial audit baseline, the repository was a coherent and navigable standards library with 87 inventoried pages, 36 technology guides, root-level guidance for Claude Code, Codex, and GitHub Copilot, six checklists, six templates, governance references, and three Python validation scripts. Follow-on security, architecture, and backend work brings the current inventory to 103 pages. Its structure and task routing are useful, and the project deliberately distinguishes draft material from approved guidance.

The mechanical baseline is healthy: `python scripts/validate_repository.py`, `python scripts/validate_structure.py`, and `python scripts/check_links.py` all passed before the audit edits. A live remote-link probe checked 126 URLs; it reported zero broken URLs and one unverified CISA URL because that host denied automated verification. These results establish repository shape and link reachability only. They do not validate technical claims, source currency, security controls, or examples.

After the audit edits, the expanded `python scripts/validate_repository.py`, `python scripts/validate_structure.py`, and `python scripts/check_links.py` all passed; all 87 standards pages remained valid and the new assessment/tracker/changelog root links were included. The post-edit external check probed 129 unique URLs with zero identified broken URLs and the same one unverified CISA host. A high-confidence credential-pattern scan of 104 repository files found no matches; this is not a substitute for provider secret scanning or human review.

The principal governance finding is **HIGH** priority: the former repository priority list put user/project constraints before legal and security obligations and did not state that repository guidance is subordinate to platform/system/developer instructions and tool-permission boundaries. The README and agent adapters now state those boundaries and the ordered project-level hierarchy. Security and threat-model guidance remains draft and needs source-by-source review before it can support production decisions.

The main documentation gap remains limited implementation examples. At the initial audit none of the 36 technology guides contained a fenced runnable example; since Phase 2E the five database guides and the database domain pages contain examples backed by `examples/database-engines`, while the other 31 guides still have none. The Phase 2D local FastAPI sample now demonstrates a REST/OpenAPI contract, multi-tenant resource authorization, transactional idempotency, a durable job workflow, trace-context correlation, structured logs, and webhook signature/replay handling. It is one SQLite/FastAPI implementation, not broad language/framework coverage or production proof. No draft guide should be treated as technically validated.

At the initial audit baseline, 29 pages were `current` and 58 were `draft`; the audit assigned 52 `NEEDS_RESEARCH`, 15 `NEEDS_IMPROVEMENT`, and 20 `READY_FOR_VALIDATION` across 87 rows. The current inventory is 110 pages: 27 `current`, 83 `draft`; the tracker has 26 `NEEDS_RESEARCH`, 35 `NEEDS_IMPROVEMENT`, and 49 `READY_FOR_VALIDATION`, with none `NOT_REVIEWED`, `VALIDATED`, or `DEPRECATED`. **No document is marked `VALIDATED`.** Security, architecture, and backend standards remain drafts pending independent qualified review. No CRITICAL finding was confirmed from the initial audit; this is not evidence that unverified guidance is safe.

The initial Git inspection found branch `main`, no commits, no configured remote, and the repository baseline consisting of untracked project files. No pre-existing staged or modified files were found. A later inspection showed `origin` configured; the user confirmed it as the intended remote. No fetch or push was performed because remote synchronization was not requested. The authorized local baseline commit is separate from any publication or release.

## Audit method and status meanings

The initial audit read the root instructions and navigation, all standards under `00-foundations` through `18-reference`, adapter files, templates, checklists, and validation scripts. The follow-on work added and locally executed one synthetic FastAPI + SQLite reference app and its tests; it also re-ran repository validators. It did not conduct a threat-model exercise against a real product, test Claude/Codex/Copilot in their separate clients, or independently verify every technical sentence against its upstream source.

Review status is separate from the repository's `current`/`draft` front-matter status:

| Review status | Meaning |
| --- | --- |
| `NOT_REVIEWED` | No substantive content review has occurred. |
| `NEEDS_RESEARCH` | Important claims, editions, or controls require authoritative-source research before improvement or approval. |
| `NEEDS_IMPROVEMENT` | The main content was inspected; actionable gaps, examples, clarity, or verification need work. |
| `READY_FOR_VALIDATION` | No known blocking editorial gap remains for this pass; a competent reviewer must validate the content and recorded evidence. |
| `VALIDATED` | A named competent reviewer has checked claims, scope, examples, references, and required verification evidence. This audit does not assign this status. |
| `DEPRECATED` | Unsafe or superseded guidance must not be applied; a replacement or retirement path is recorded. No page was deprecated in this audit. |

Priority uses the definitions in the task: CRITICAL means plausible severe breach, data loss, or dangerous production behavior; HIGH means major correctness, security, architecture, or reliability risk; MEDIUM means important missing implementation or engineering detail; LOW means a non-blocking editorial or maintenance improvement. Priorities identify review urgency, not measured likelihood.

## Repository inventory

| Section | Pages | Audit observation |
| --- | ---: | --- |
| `00-foundations` | 5 | Useful shared principles and workflow guidance; validate their applicability and normative meaning. |
| `01-architecture` | 3 | At the initial audit baseline, system design, patterns, and ADRs were present; the follow-on architecture batch has since added principles and style selection. |
| `02-development` | 5 | Covers coding, type safety, errors, docs, and refactoring; implementation examples are absent. |
| `03-frontend` | 1 | One broad frontend baseline; accessibility and framework-specific behavior need research. |
| `04-backend` | 5 | Backend baseline, API design, data integration, background processing, and observability; detailed guidance and one shared executable example now exist, with engine/queue/telemetry validation still open. |
| `05-databases` | 1 | Broad database baseline; engine-specific documents add breadth but not runnable migrations or queries. |
| `06-security` | 2 at initial audit | Security baseline and threat modeling; the audit identified missing implementation profiles and scenario review. |
| `07-devops`–`13-git-and-workflows` | 7 | Delivery, infrastructure, networking, testing, performance, reliability/incident response, and change management. |
| `14-technology-standards` | 37 | 36 technology guides plus catalog; all 36 guides are drafts. |
| `15-ai-agent-protocols` | 7 | Short task-oriented protocols, mostly current; hierarchy correction was applied during this audit. |
| `16-checklists` | 6 | Concise review aids; useful prompts, not evidence that controls work. |
| `17-templates` | 6 | Practical blank structures; by design they require project-specific evidence. |
| `18-reference` | 4 | Source, writing, glossary, and self-assessment guidance. |
| **Initial audit total** | **87** | **29 front-matter `current`; 58 `draft` at baseline.** |

Current follow-on inventory: **110 pages** (27 `current`, 83 `draft`); `05-databases` now contains eight pages; `01-architecture` now contains nine pages, `04-backend` has five pages, `06-security` contains eight pages, and `15-ai-agent-protocols` contains eight pages. Added pages and expanded coverage are not approval evidence.

Other inspected assets: `README.md`, `INDEX.md`, `PROGRESS.md`, `AGENTS.md`, `CLAUDE.md`, `CODEX.md`, `CONTRIBUTING.md`, `.github/copilot-instructions.md`, `LICENSE` (MIT), and `scripts/{validate_repository,validate_structure,check_links}.py`. `CHANGELOG.md` and this assessment/tracker were added as audit outputs. No CI workflow or validator test suite was found in the inspected inventory at the initial audit; a `Validate` workflow was added on 2026-12-07.

## Domain-by-domain assessment

### Foundations and architecture

The foundations provide coherent decision, maturity, and definition-of-done language. `engineering-maturity.md` explicitly rejects universal scores, which avoids false precision. The architecture batches now distinguish design heuristics from styles, describe trade-offs for 16 profiles, add strategic/tactical DDD and failure-aware distributed-systems guidance, provide system-design/API-integration and two reference architectures, and complete the ADR lifecycle, severity-rated review checklist, and 12-step architecture agent workflow. On 2026-12-06, the official HTTP, OpenAPI 3.2.1, GraphQL, gRPC, Protocol Buffers, CloudEvents 1.0.2, Pact, ADR community/Nygard, and architecture-framework sources cited for this work were directly inspected; the external checker checked 207 URLs, found 0 broken, and could not verify 17 (NIST hosts timed out or denied verification, as did MySQL/CISA endpoints). These checks do not establish complete claim accuracy or substitute for independent review. All architecture standards remain draft pending competent review; the revised checklist and ADR template were downgraded to draft until independently reviewed.

### Software development, backend, and frontend

The development pages cover core concerns but do not show complete, reviewable code flows. Review mandatory versus recommended language, failure behavior, compatibility, dependency policy, and production diagnostics. Phase 2D added backend/API detail and the shared executable sample below; the API contract is tested against a checked-in OpenAPI description. Frontend guidance still needs concrete accessible interaction examples, browser/security boundary treatment, state/request lifecycle decisions, and framework-version compatibility.

### Phase 2D backend/API implementation status — 2026-12-06

Five backend standards now cover application architecture and lifecycle, API implementation, data integration, background processing, and observability. The 14 prioritized technology guides plus the Go services guide now link to this common baseline; the version-sensitive claims in those pages were checked against official sources on 2026-12-06. The guides and five domain standards remain drafts, and the technology pages still lack framework-specific executable examples.

The local FastAPI sample's `scripts/check.ps1` passed 30 pytest cases, formatting/lint, Bandit, `pip-audit`, and `pip check` on Python 3.14.3 with its pinned dependencies. Tests cover positive and negative API, authorization, idempotency, job, trace-context/logging, and webhook behavior. The OpenAPI artifact documents runtime error responses and is compared for exact equality. On 2026-12-06 the repository validator passed all 103 standards pages, structure and internal links passed, and external reachability checked 227 references with zero identified broken and seven not verified. These checks do not establish production behavior: there are no distributed queue leases/retries/DLQ/scheduler, dependency-timeout or pool-exhaustion exercise, real OpenTelemetry spans/exporter/metrics, provider-specific webhook signature, or OAuth/OIDC integration. The sample and standards remain pending independent review.

### Databases and data

The general database standard and five engine guides mention migrations, least privilege, backups, indexes, recovery, and workload-based tuning. That is good coverage at the decision level. There are no runnable schema, transaction, migration, backup/restore, or query-plan examples. Review engine-specific semantics rather than transferring generic advice: isolation, DDL locking, transaction guarantees, replication/failover, consistency, retention, encryption, and restore behavior differ by product and hosted service. Treat exact versions and service guarantees as an input to the standard, not an implied current fact.

### Security and privacy

The follow-on security batch expanded the baseline, threat-modeling method, secure coding, authentication, authorization, API, secrets, vulnerability, testing, database, infrastructure, and incident guidance, with dated OWASP/NIST/IETF/CISA references. At that checkpoint, the fictional threat model and local FastAPI + SQLite sample had 15 tests; Phase 2D extended the sample and updated the threat model as detailed below. The material remains draft and has not received independent qualified approval. OAuth/OIDC provider integration, MFA/recovery, cloud IAM, production network, secrets-manager configuration, and operational vulnerability SLAs remain outside the sample and require separate product-specific review. Do not convert an awareness list into a compliance claim.

### Security follow-on implementation status — 2026-12-06

At the security-only checkpoint, six new standards had been added and existing security-adjacent pages expanded. That historic 93-page snapshot had 50 `NEEDS_RESEARCH`, 16 `NEEDS_IMPROVEMENT`, and 27 `READY_FOR_VALIDATION`; the current 103-page tracker is summarized above. The security batch assigned four new pages `READY_FOR_VALIDATION` and two `NEEDS_RESEARCH`; the baseline and threat-modeling standard were also ready for competent validation. `security-testing` has evidence for a selected local toolchain, and the AI review protocol explicitly requires ten checks. The original sample checkpoint had 15 tests; Phase 2D extended it to 30 passing cases as recorded above. No security page is validated. A competent independent reviewer must still assess the standards, threat model, code, source applicability, and residual risks.

### Delivery, infrastructure, and networking

Delivery and infrastructure guidance covers immutable artifacts, controlled changes, rollback, identity, secrets, policy, and recovery in broad terms. The seven infrastructure technology pages name meaningful failure and security concerns, but lack runnable Dockerfiles/workflows/manifests/IaC examples and provider/version-specific support boundaries. Review GitHub Actions permission and artifact trust, Terraform state exposure and recovery, Kubernetes policy and upgrade semantics, image provenance, cloud identity boundaries, and safe Nginx/TLS proxy examples. Networking guidance needs a decision example for trust zones, DNS, egress, certificates, and timeouts, verified against relevant RFCs and provider behavior.

### Testing, performance, reliability, and change management

Testing, performance, SRE, and incident guidance cover the right areas at a high level, including operational readiness and verification. Improve these with workload and risk-based test matrices, SLO/error-budget and alert examples, load-test assumptions, capacity and overload controls, restore/failover exercises, incident roles, and change/rollback examples. Avoid ungrounded numerical targets: project owners must choose values from service objectives and measured behavior. The checklists support reviews but cannot substitute for test artifacts or demonstrated recovery.

### AI instructions, templates, and checklists

The library is relatively context-efficient: agents are directed to a short root contract and task index, then to relevant documents. The Codex contract is `AGENTS.md`; Codex-specific content is a short adapter. Claude has `CLAUDE.md` and can use the portable contract. GitHub Copilot support depends on client/surface; GitHub documents that some clients combine applicable instruction files without a general precedence order, and capabilities vary. Keep adapters concise and test actual discovery in each supported client/version. Treat these Markdown rules as guidance, not enforcement: Claude Code documentation explicitly describes instruction files as context rather than enforced configuration. Use platform controls/hooks for hard boundaries.

The hierarchy is now explicit: applicable platform/system/developer and tool permission/safety constraints cannot be overridden by this repository; then applicable legal, regulatory, contractual, and security obligations govern the task; then user requirements, project constraints/architecture, repository MUST/MUST NOT standards, SHOULD/SHOULD NOT recommendations, and context-dependent optimizations. Several standards still use imperative prose under `Requirements` without explicit normative strength. Normalize this in small edits. Templates have useful headings but no example of a completed artifact; add one safe, fictional worked example only where it materially teaches use.

## Technology coverage assessment

All 36 requested pages exist: 10 languages, five frontend frameworks, nine backend runtimes/frameworks, five databases, and seven infrastructure/cloud tools. The catalog and index make them findable. All remain `draft` and have no fenced runnable example on their own pages. Phase 2D added source-checked release/support context to the 14 priority backend technologies and Go services and routed them through shared backend guidance. Their framework-specific behaviors and examples still need a named-toolchain review; the remaining technology pages need the same version/source evidence as their review batches proceed.

No concrete incorrect version claim was confirmed. The examined source set indicates: OWASP Top 10:2025 is the current released web awareness edition; OWASP API Security Top 10:2023 is the edition referenced in the current official API project materials; NIST SP 800-218 v1.1 is final while SP 800-218 Rev. 1 / SSDF v1.2 was listed as a draft on NIST's publication page. The repository should name those editions and distinguish draft from final where it relies on them. Its OWASP web reference already names 2025; the API project reference does not pin 2023. `OpenAPI` uses a `latest` URL, which is intentionally dynamic but should be paired with the reviewed OAS version when writing version-sensitive guidance.

For each technology, review official release/support policy and the exact dependency/provider edition, then write at least one minimal, safe, version-stated example and a negative/failure case. Compile, lint, validate, or run the example with a documented toolchain before marking it validated. A link probe only establishes that an endpoint responded; it does not establish that it is authoritative for the claim or current for a supported version.

## Critical gaps and priority findings

No finding met the CRITICAL definition based on evidence reviewed. The following HIGH items should lead the next work:

| Priority | Finding | Documents / action |
| --- | --- | --- |
| HIGH | The repository hierarchy previously failed to put platform/system/developer instructions and tool permission boundaries above repository guidance and placed user/project constraints ahead of legal/security obligations. | README, AGENTS, adapters, universal/autonomous protocols. The hierarchy is now stated consistently in these files; validate instruction discovery and behavior in the supported clients. |
| HIGH | Security and threat-model standards remain draft and are not backed by claim-to-source verification or worked implementation/evidence examples. | `06-security/*`, security protocol/checklist, threat-model template, API/backend and delivery pages. Run security-first source review and add a focused worked threat model and secure/negative examples before approval. |
| HIGH | Backend/API/database/delivery/reliability advice could be mistaken for production-ready guidance even though it is concise prose without executable verification examples. | Keep affected pages explicitly draft. Prioritize authorization, state changes/migrations, artifact trust, recovery, and failure behavior in the next technical review batches. |

MEDIUM findings include undefined normative force in imperative prose; no runnable examples; no explicit version/source basis for technology claims; a weak automated Markdown parser and no validator tests or CI gate; and no reviewer/evidence trail for `current` pages beyond owner/date metadata. LOW findings include dynamic links without a nearby edition note, occasional lack of worked template examples, and keeping catalog/routing terminology synchronized.

## Contradictions and unclear rules

1. **Priority order (corrected in this audit):** the former README order put user/project constraints before legal, regulatory, and security obligations and did not mention platform/system/developer or tool-permission constraints. README, AGENTS, all three adapters, and the universal/autonomous protocols now state the boundary and order. Client-level instruction discovery and behavior still need validation.
2. **Normative strength:** README says MUST/MUST NOT are mandatory and SHOULD/SHOULD NOT are recommendations, while the documentation standard requires authors to distinguish normative strength. Multiple `Requirements` lists contain imperative sentences without MUST/SHOULD. A reader cannot reliably determine which are policy and which are advice. Update the individual rules in their review batch; do not loosen README's rule.
3. **Front-matter `current` versus audit evidence:** the documentation standard defines `current` as reviewed and approved, but the repository has no reviewer identity or approval record to substantiate that state. Dates are not sufficient proof. Do not silently demote or re-approve pages from this observation; have the designated owner confirm each page and attach review evidence.
4. **Instruction distribution:** `CLAUDE.md`/`AGENTS.md` coexist intentionally; Copilot combines files differently across clients. Avoid duplicate contradictory rules and verify which files load in the actual target UI/CLI. Do not rely on `CODEX.md` being automatically discovered where `AGENTS.md` is the supported contract.

## Outdated guidance and source currency

The audit did not confirm a specific obsolete recommendation. That conclusion is limited: most claims were not checked sentence by sentence. Dynamic version-dependent sources and products still need owner-led review. Pin the exact edition where the source provides editions; date the source check; record when an upstream change invalidates advice. Examples to handle explicitly are NIST SSDF v1.1 final versus v1.2 draft, OWASP Top 10:2025, OWASP API Security Top 10:2023, RFC 9110/9457/9325, WCAG 2.2, and the selected OpenAPI 3.x edition. Do not refer to a draft NIST publication as final or treat an awareness list as a control standard.

Selected official-source checks (checked 2026-12-05):

- [NIST SSDF publications](https://csrc.nist.gov/projects/ssdf/publications) lists SP 800-218 v1.1 as final (2022-02-03) and SP 800-218 Rev. 1 / v1.2 as draft (2025-12-17); use the final edition as the normative baseline unless draft use is explicitly labeled. The server returned 404 to the checker's HEAD request for this URL, but a direct GET returned HTTP 200. The checker now falls back to a range GET for HEAD 404 responses to avoid reporting a false broken link.
- [OWASP Top 10 project](https://owasp.org/projects/top-ten) identifies 2025 as its latest released edition.
- [OWASP API Security Top 10 2023](https://api-security.owasp.org/editions/2023/en/0x00-header/) identifies API1:2023–API10:2023; record the edition beside the reference.
- [OpenAI Codex AGENTS.md guide](https://developers.openai.com/codex/guides/agents-md/) describes `AGENTS.md` discovery; [Claude Code memory/instructions](https://code.claude.com/docs/en/memory) documents `CLAUDE.md`, `AGENTS.md`, and context behavior; [GitHub Copilot custom instructions](https://docs.github.com/en/copilot/concepts/prompting-and-context/custom-instructions) documents client-specific instruction support and precedence behavior.
- Relevant stable standards already referenced include HTTP Semantics [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110), HTTP Problem Details [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457), TLS recommendations [RFC 9325](https://www.rfc-editor.org/rfc/rfc9325), and [WCAG 2.2](https://www.w3.org/TR/WCAG22/). Validate each recommendation against the cited section and applicability.

## Security weaknesses and verification limits

Security coverage is broad in topic but shallow in implementable evidence. The most important work is to make authorization and session rules testable, state data classification/retention boundaries, document secret/key lifecycle and emergency rotation, bound resource consumption, define safe failure/logging behavior, and map mitigations to negative tests. For software supply chain and deployment, define trust roots, provenance verification, least-privilege credentials, artifact promotion, and recovery evidence. For privacy, identify data minimization, access, deletion/retention, and region/transfer questions without asserting legal compliance.

No specific exploitable vulnerability or clearly dangerous instruction was established from the text reviewed. That is not a security sign-off. Draft pages remain unsuitable as sole release controls until a qualified owner checks the implementation against current product documentation and representative abuse cases.

## Documentation and validation weaknesses

- 31 of the 36 technology pages contain no fenced, executable examples; the five database guides gained tested examples in Phase 2E. One separate local security app now demonstrates selected controls, but domain and technology guidance is still concise and generally lacks end-to-end patterns, realistic failure paths, and verification outputs.
- Sources are usually official links, but technology pages do not record which product/runtime version, release date, or specific claim those links support. Dynamic pages can change without leaving an audit trail.
- The docs require source/version detail and explicit MUST/SHOULD semantics, yet their own guidance and implementation do not consistently provide either.
- The metadata parser is a small line-oriented YAML subset, not a YAML parser. Markdown link and heading-anchor detection are regex-based, so reference links, nested Markdown, code fences, and non-GitHub anchor rules may be missed. The link checker only probes URL reachability; access-denied/transient responses can leave links unverified while the command exits PASS. It retries a range GET for HEAD 404 responses so method-specific behavior is less likely to create a false failure.
- The validators have no test suite. Since 2026-12-07 they run in the `Validate` GitHub Actions workflow on pushes to `main` and pull requests. A passing run is still useful evidence for the subset it checks, but not a correctness or completeness argument.
- Current pages carry owner and dates but no recorded reviewer, source-evidence list, approval note, or review change history. Keep the existing status untouched until an accountable owner reconciles it.

## Recommended review order

1. **Instruction safety and governance:** align universal/autonomous protocols with the corrected hierarchy; check adapter load behavior; normalize MUST/SHOULD semantics and define how a `current` page earns/retains approval.
2. **Security, identity, and API authorization:** security baseline, threat modeling, backend/API guidance, security checklist/protocol, and the threat-model template. Verify OWASP/NIST editions and build negative tests first.
3. **Data and recovery:** database baseline and engine-specific migrations/transactions/backup/restore; then reliability/incident procedures. Data-integrity and restore failures have high impact.
4. **Delivery and infrastructure trust:** build, CI permissions, artifact provenance, cloud identities, secrets, Terraform state, Kubernetes policy/upgrade, and network/proxy/TLS boundaries.
5. **Architecture and implementation foundations:** system design, architecture patterns/ADRs, coding/type/error standards, then framework-specific backend/frontend guides.
6. **Testing, performance, and SRE:** define evidence and workload assumptions, test architecture and overload/recovery, then use those patterns in reliability and incident guidance.
7. **Remaining technology guides and documentation governance:** compile/validate examples, pin source basis, check glossary/routing, validator unit/fixture coverage, CI, and release acceptance.

## Detailed execution plan

Each batch is a focused review, not a wholesale rewrite. An owner should finish the batch's references and examples before opening the next dependent batch. The tracker names per-document next actions; this plan defines batch-level evidence and exit gates.

| Batch | Documents | Expected improvements and research | Required example | Verification and acceptance | Dependencies and completion |
| --- | --- | --- | --- | --- | --- |
| **A. Architecture and system design** | `01-architecture/*`, architecture design protocol, foundation decision-making, architecture-review checklist, ADR template | Set system boundaries, coupling, consistency/availability trade-offs, security, operations, and pattern applicability; distinguish sourced requirements from context-dependent decisions. | System-design estimates, DDD boundary example, API event contract, two reference-architecture diagrams, and ADR examples that compare viable choices and consequences. | Repository structure/internal/external-link checks pass; arithmetic and event JSON example checked; directly inspect authoritative protocol, architecture, and ADR sources. An experienced architect/security reviewer must still trace requirements, diagrams, sources, and severity decisions. | Content work complete. Keep status in progress until competent independent reviewer sign-off and evidence are recorded in the tracker; do not promote all pages by batch. |
| **B. Software development and coding** | `02-development/*`; language guides in `14-technology-standards/languages/*` in small groups | Check language/compiler/runtime versions, secure defaults, dependency policy, type/error semantics, compatibility, docs, and refactoring risk. Use official language docs and relevant CWE/OWASP guidance; do not impose one style across languages without reason. | A minimal compiling example per language family showing validation, typed failure, safe resource cleanup, and a focused test; add one bad-input/failure case. | Compile/lint/test with pinned toolchain; source check every non-obvious rule; reviewer signs off on language-specific semantics and error/security behavior. | Depends on documentation/normative rules from governance batch and testing strategy. Complete each small language subset independently; no status promotion without recorded command/version/output. |
| **C. Backend and frontend engineering** | `03-frontend/*`, `04-backend/*`, API and framework pages in technology guides; work by framework family | Verify auth/authz, API contracts, validation, idempotency, pagination/limits, browser boundaries, accessibility, state, compatibility, and framework support policy. Research OWASP API Top 10:2023, OWASP Top 10:2025, RFC 9110/9457, WCAG 2.2, and official framework docs. | End-to-end API resource route with object-level authorization, schema validation, bounded pagination, RFC 9457 error response, and contract test; frontend keyboard-accessible form/state example. | Run framework-native type/lint/test and API contract/accessibility checks; test unauthorized, invalid, duplicate/retry, rate-limit, and failure cases. | Depends on B for code/error patterns and E for security policy. Complete one framework/version combination at a time; record supported edition and upgrade triggers. |
| **D. Database engineering** | `05-databases/*`, five database guides and SQL guide | Validate data modeling, transactions/isolation, migrations/locking, access control, encryption, pooling, replication, backups, restore, failover, and engine/service version claims against official docs. | Safe schema migration plus rollback/forward strategy; parameterized query/transaction and a tested backup/restore procedure for each chosen engine family. | Run migration and query checks against the pinned engine; inspect plans on a declared fixture; exercise restore/recovery and privileges; document environment limitations. | Security baseline and test strategy are prerequisites. Review relational and embedded/NoSQL stores in separate small batches. Complete only with a demonstrated restore and verified migration compatibility. |
| **E. Security and privacy** | `06-security/*`, security-review protocol/checklist, threat-model template, security portions of API/backend and delivery guides | Map claims to current NIST SP 800-218 v1.1 final (label v1.2 draft if discussed), OWASP editions, NIST 800-63-4, RFCs, and primary product docs. Define control applicability, evidence, exception ownership, vuln response, data classification/retention, identity/key/session lifecycle, and abuse-case coverage. | A fictional, bounded threat model with data flow, one broken object-level authorization issue, mitigation owner, negative test, residual risk, and expiry-bound exception. | Security reviewer validates source editions; execute representative negative/security tests and secret scanning; no compliance claim without an applicable control mapping and evidence. | Highest priority; align instruction precedence first. Completes before security-related production standards can become approved. |
| **F. DevOps and infrastructure** | `07-devops/*`, `08-infrastructure/*`, Docker, GitHub Actions, Terraform, Kubernetes, Linux, Nginx, cloud-platform guide | Verify least privilege, artifact provenance, runner/action pins, state security/recovery, identity federation, image/runtime hardening, cluster upgrade/policy, OS lifecycle, proxy/TLS, provider region/SLA/quota, and cloud-service differences. Use CNCF and official vendor docs, not generalized provider equivalence. | A minimal build-and-promote workflow and a small IaC/deployment example with permissions, provenance, non-root runtime, secrets by reference, rollback, and an explicitly fictional environment. | Workflow/IaC validators; policy/security checks; ephemeral deployment exercise; plan review; confirm no credentials. Reviewer records versions and provider-specific caveats. | Depends on E for security controls and D for migration/restore. Split CI/artifacts, infrastructure as code, and runtime/cloud into separate sub-batches. |
| **G. Network engineering** | `09-networking/*`, network-related Nginx/cloud references, network/security sections of deployment standards | Verify addressing, DNS, TLS termination, trust proxy boundaries, egress, segmentation, timeouts, retries, MTU/health assumptions, certificate renewal, and provider-specific routing with current IETF/vendor sources. | One request path/trust-boundary diagram showing client, proxy, service, DNS, identity, timeout budgets, and failure behavior; a safe forwarded-header/TLS configuration fragment. | Reviewer checks RFC 9325 and applicable RFCs; run config/lint checks and failure/timeout scenarios in a controlled environment; confirm no open proxy/trust-all behavior. | Coordinate with C/F so examples share one trust model. Complete with security review and documented deployment assumptions. |
| **H. Testing and quality assurance** | `10-testing-and-quality/testing-strategy.md`, test-plan template, code/release checklists | Make test selection risk- and behavior-based; clarify unit/integration/contract/system/acceptance, isolation, privacy-safe fixtures, flake handling, accessibility, load, security, and test evidence. Research official testing tooling and relevant standards. | Trace one feature requirement to unit, integration, contract, accessibility/security, and rollout checks, with expected outcomes and failure injection. | Run the example suite in a clean environment; check determinism, setup/teardown, sensitive data handling, and report actual output. | Use B–G examples as test subjects. Complete when documented test layers cover a real risk path and each test has observable acceptance behavior. |
| **I. Performance and scalability** | `11-performance-and-scaling/performance-baseline.md`, technology performance sections, test-plan/perf checklist portions | Verify measurement methods, workload definitions, latency percentiles, resource saturation, cache/queue trade-offs, cost and scaling bounds, and client-side performance with official vendor/project guidance. Replace generic tunables with measurement-based decisions. | A reproducible workload definition, baseline/result table, bottleneck hypothesis, and one bounded optimization/rollback decision. | Run a representative load/profiling exercise with tool/version, hardware/workload assumptions, warm-up and data caveats; avoid presenting a local benchmark as universal. | Depends on H and relevant technology batches. Complete when every numeric recommendation has local evidence or is clearly labeled as an example parameter, not a universal target. |
| **J. Reliability and SRE** | `12-reliability-and-sre/*`, incident checklist/template, release readiness, relevant cloud/network/db guidance | Verify SLO/service-level indicator definitions, alert quality, error budget policy, overload, retries/timeouts, dependency failure, DR, on-call ownership, incident command, evidence preservation, and learning actions. Research Google SRE/OpenTelemetry and official platform recovery behavior. | Worked fictional service with user-centered SLI/SLO, alert/runbook, dependency degradation, recovery objectives, incident timeline, and verified restore/failover action. | Tabletop or fault exercise; alert/noise and runbook review; show restore evidence; ensure target values are service-specific and approved by the owner. | D/G/H/I feed examples. Complete with operational owner sign-off and linked evidence, not a prose-only checklist. |

**Batch D status (2026-12-07):** content work and executable examples are in place: migration compatibility (online DDL behavior), parameterized queries and transactions, privileges, and a backup-restore round trip are demonstrated for PostgreSQL 19.0, MySQL 9.7.4, MongoDB 9.0.8, SQLite 3.53.1, and (cache behavior) Redis 8.12.1. Not yet demonstrated: PITR, physical backups, failover, replication lag, poolers, and the SQL language guide. Independent reviewer sign-off is still required before any page is `VALIDATED`.

Governance work runs through every batch: synchronize `INDEX.md`, `PROGRESS.md`, `QUALITY_ASSESSMENT.md`, `REVIEW_TRACKER.md`, and `CHANGELOG.md`; validate links/metadata; stage only the batch; inspect staged diff and secrets; and commit only with authorization. Reassess the validator itself in the final governance pass, add tests/CI only after agreeing on a maintainable implementation, and verify all agent instruction files in the clients actually supported.

## Acceptance criteria

Promote an individual standard only when all applicable items are evidenced in its tracker row and the owner/reviewer approves:

1. Scope, audience, applicability, assumptions, and decision criteria are explicit.
2. Mandatory, recommended, and context-dependent guidance are distinguishable; exceptions have an owner and expiry/review trigger.
3. Material technical/security claims cite authoritative sources with edition/version and a recorded check date; live links alone are insufficient.
4. At least one practical example demonstrates normal and relevant failure/security behavior; executable examples have recorded successful validation with tool/version.
5. Security, privacy, performance, testing, operations, migration, and recovery sections address applicable risks or explain why they do not apply.
6. Requirements have observable verification evidence and do not overclaim legal or standards-body compliance.
7. A competent reviewer independent of the substantive change checks correctness, usability, source currency, contradictions, and unsafe implications.
8. Related links, index routing, progress, review status, and changelog are updated; repository validation passes and warnings are accounted for.
9. `VALIDATED` records reviewer role/name as permitted, review date, source editions, example commands/results, and unresolved risk. `current` front matter is not used as a substitute for this record.
10. A stable SemVer release is withheld until all critical/high findings are closed or explicitly accepted by an authorized owner, all release-scope pages are validated, and the release notes/version are reviewed.

## Outstanding risks

- Most domain and all technology-specific guidance remains draft; none received full technical validation in this pass.
- The audit is a documentation review, not a penetration test, compliance assessment, production-readiness sign-off, or independent review by a named subject-matter expert.
- The Phase 2D FastAPI sample passes its selected local checks, but most domain guides and all technology pages still lack runnable examples. Passing checks do not rule out implementation flaws; examples and standards require independent review.
- Live source pages and vendor support policies can change after the audit date. Recheck on review trigger and before implementation/release.
- One CISA URL was not remotely verified due host refusal; all other 125 probed URLs returned without an identified broken-link error, but semantic relevance was not established.
- The repository currently has no remote and no prior commit history. The first authorized commit must be reviewed as an initial complete baseline, not treated as a published release.
- Markdown/YAML validation is regex/subset-based, can miss syntax and semantic errors, and has no test suite; the CI workflow added on 2026-12-07 runs it but does not make it more precise.
- No actual Claude Code, Codex, or Copilot client/session was configured for an instruction-loading integration test during this review.
