# Engineering Standards

An actionable, technology-aware engineering knowledge base for developers and AI coding agents. It helps a small team or independent developer make sound decisions across the software lifecycle without loading the entire library into every task.

## Start here

1. Read [AGENTS.md](AGENTS.md) for the short operating contract and instruction precedence.
2. Use the [standards index](INDEX.md) to select only the material relevant to the task.
3. For substantial work, follow the [universal agent protocol](15-ai-agent-protocols/universal-agent-protocol.md).
4. Apply the [definition of done](00-foundations/definition-of-done.md) before calling work complete.

Claude Code and Codex adapters are in [CLAUDE.md](CLAUDE.md) and [CODEX.md](CODEX.md). GitHub Copilot's repository adapter is [.github/copilot-instructions.md](.github/copilot-instructions.md). Other tools can use AGENTS.md or adapt the portable guidance; support for particular filenames varies by product and version.

A [local-only FastAPI backend reference](examples/secure-fastapi/README.md) demonstrates a tenant-scoped REST API, idempotency, durable job workflow, W3C trace-context correlation, structured logging, webhook signature/replay handling, and positive/negative tests. Its [worked threat model](examples/secure-fastapi/THREAT_MODEL.md) and limitations are explicit; it is not a production security certification.

## How to use this library

- Applicable platform, system, and developer instructions and tool permission or safety boundaries constrain this library. Repository instructions cannot override them.
- Within the task, apply this hierarchy: applicable legal, regulatory, contractual, and security obligations; explicit user requirements; project constraints, existing architecture, and recorded decisions; mandatory repository standards; recommended practices; then context-dependent optimizations.
- A mandatory rule uses **MUST** or **MUST NOT**. A recommendation uses **SHOULD** or **SHOULD NOT** and requires a reasoned exception when not followed. Context-dependent guidance names the deciding factors. These words describe this library's requirements and do not claim standards-body conformance.
- Identify conflicts and their impact; do not silently discard a higher-priority constraint. Ask a focused question when ambiguity materially affects security, data integrity, architecture, or user-visible behavior.
- Prefer a small, focused implementation that follows the existing design. Record consequential decisions and trade-offs.
- Verify claims with observed commands, test results, and source references. Mark unverified work and limitations plainly.

## Library map

See [INDEX.md](INDEX.md) for task-to-standard routing, lifecycle coverage, and current phase status. [CONTRIBUTING.md](CONTRIBUTING.md) describes how standards are proposed, reviewed, maintained, and retired.

## Current status

The repository contains Phase 1 foundations, domain and technology drafts for Phases 2–5, plus Phase 6 navigation, governance, and validation. Phase 2D has a focused backend/API standards set and a local reference implementation. Phase 2E adds seven focused database standards, expanded engine guides, and [executable database examples](examples/database-engines/README.md). Phase 2G rewrites all ten language guides (TypeScript, JavaScript, Python, Bash, Go, Rust, Java, PHP, C#, and SQL) with current version context and [tested language examples](examples/languages/README.md). Phase 2H rewrites the Docker, Nginx, GitHub Actions, Linux, Kubernetes, Terraform, and cloud platforms guides with [tested infrastructure examples](examples/infrastructure/README.md), splits networking into an entry page plus TLS and timeout/retry standards with [tested networking examples](examples/networking/README.md), splits delivery into an entry page plus CI and supply-chain and release and rollback standards, and splits infrastructure into an entry page plus a backup and disaster-recovery standard. Phase 8 has started with standards for domains and DNS and for email domain authentication, backed by [tested DNS examples](examples/dns/README.md) and a tested Route 53 module, a short [hosting and edge](08-infrastructure/hosting-and-edge.md) guide with a tested CloudFront static site module, and payment standards ([payment integration](04-backend/payment-integration.md), [money and ledgers](04-backend/money-and-ledgers.md), [payment card security](06-security/payment-card-security.md)) and [regional payment methods and rules](04-backend/regional-payments.md) with Panama in depth, backed by [tested payments examples](examples/payments/README.md). Phase 4 has started with reliability: the [reliability baseline](12-reliability-and-sre/reliability-baseline.md) is now an entry page with standards for [SLOs and alerting](12-reliability-and-sre/slos-and-alerting.md) and [overload and graceful degradation](12-reliability-and-sre/overload-and-degradation.md), backed by [tested reliability examples](examples/reliability/README.md), and with performance: the [performance baseline](11-performance-and-scaling/performance-baseline.md) is an entry page with standards for [measuring performance](11-performance-and-scaling/measuring-performance.md) and [capacity planning](11-performance-and-scaling/capacity-planning.md), backed by [tested performance examples](examples/performance/README.md), and with testing and incidents: the [testing strategy](10-testing-and-quality/testing-strategy.md) is rewritten with [tested testing examples](examples/testing/README.md), and [incident management](12-reliability-and-sre/incident-management.md) defines roles, severity levels, reporting clocks, and a tabletop scenario. The comprehensive review's research batches have rewritten [error handling](02-development/error-handling.md), backed by [tested error-handling examples](examples/error-handling/README.md), and [vulnerability management](06-security/vulnerability-management.md), backed by [tested vulnerability triage examples](examples/vulnerability-triage/README.md), and mapped the [security review checklist](16-checklists/security-review.md) to evidence and sources; the first improvement batch rewrote [background processing](04-backend/background-processing.md) and [data integration](04-backend/data-integration.md), backed by [tested background-job examples](examples/background-jobs/README.md), and the second rewrote [backend observability](04-backend/observability.md), backed by [tested observability examples](examples/observability/README.md) that use the OpenTelemetry SDK, and the third made the [backend baseline](04-backend/backend-baseline.md) an entry page that routes to tested evidence and rewrote the [release readiness checklist](16-checklists/release-readiness.md) around evidence; the fourth rewrote the [threat model template](17-templates/threat-model.md) and the [security review protocol](15-ai-agent-protocols/security-review-protocol.md); the fifth rewrote the [coding standard](02-development/coding-standard.md), [type safety](02-development/type-safety.md), and [refactoring](02-development/refactoring.md) pages, backed by [tested development examples](examples/development/README.md); the sixth rewrote the [FastAPI](14-technology-standards/backend/fastapi.md) and [Django](14-technology-standards/backend/django.md) guides, backed by [tested Python web framework examples](examples/python-web/README.md); and the seventh rewrote the [Node.js](14-technology-standards/backend/nodejs.md), [Express](14-technology-standards/backend/express.md), and [NestJS](14-technology-standards/backend/nestjs.md) guides, backed by [tested Node.js web framework examples](examples/node-web/README.md). Phase 2F adds seven focused frontend standards, rewritten React, Next.js, Vue, Angular, and Svelte guides, a Vite guide, and executable frontend examples ([accessibility, forms, and security](examples/frontend-a11y/README.md); [Vite build](examples/frontend-vite/README.md)). All remain pending independent review. The [progress tracker](PROGRESS.md) records what is implemented and what remains. Consult each page's status: draft guidance is not an approved normative standard.

The independent quality review and per-document review state are recorded in [QUALITY_ASSESSMENT.md](QUALITY_ASSESSMENT.md) and [REVIEW_TRACKER.md](REVIEW_TRACKER.md). The current inventory has 134 standards pages; content status and review evidence remain distinct. [CHANGELOG.md](CHANGELOG.md) records repository changes; release versioning and maintenance rules are in [CONTRIBUTING.md](CONTRIBUTING.md).

## Keep it current

Guidance can age. Technology-specific documents must name a version or review date and link to authoritative sources. Check source versions before relying on fast-changing advice. Report outdated or conflicting guidance through the process in CONTRIBUTING.md.

## Validation

Run the repository checks with Python 3.10 or later:

    python scripts/validate_repository.py

The validator checks document metadata, internal Markdown links, identifiers, required template sections, common terminology variants, external URL syntax, and repository structure. Run python scripts/check_links.py --external to probe remote URLs; access-denied or transient responses are reported as unverified warnings. These checks are mechanical, not proof of technical correctness or completeness. See [the validation standard](18-reference/validation-and-self-assessment.md).

## License

This repository is licensed under the MIT License; see [LICENSE](LICENSE).
