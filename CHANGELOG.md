# Changelog

Changes to this repository are recorded here. Dates use ISO 8601. Published releases will use Semantic Versioning as defined in [CONTRIBUTING.md](CONTRIBUTING.md). A commit does not by itself create a release.

## [Unreleased]

### Added

- Independent quality assessment and document-by-document review tracker.
- Permanent repository stewardship and Git maintenance guidance.
- Security standards for authentication, authorization, API security, secrets, vulnerability management, and security testing.
- Architecture principles with over-application guidance and a style catalog covering 16 architectural approaches.
- Domain-Driven Design and distributed-systems standards covering domain boundaries, invariants, consistency, delivery semantics, and failure handling.
- Repeatable system-design methodology, API/integration decision guidance, and technology-neutral modular-monolith and asynchronous-service reference architectures.
- An architecture design protocol with 12 required steps, explicit ADR requirements, and a severity-rated architecture review checklist.
- Backend engineering and API design guidance covering application boundaries, lifecycle, concurrency, performance, API contracts, compatibility, data integration, background processing, and observability.
- FastAPI reference scenarios and tests for a checked-in OpenAPI description, tenant-scoped REST, transactional idempotency, a durable job workflow, W3C trace-context correlation, and signed/replay-protected webhook acceptance.
- A `Validate` GitHub Actions workflow that runs the repository validators and the FastAPI example's tests, lint, Bandit, and dependency audit on pushes to `main` and pull requests, with SHA-pinned actions and read-only permissions.
- Seven focused database standards: data modeling and integrity, transactions and concurrency, indexing and query performance, migrations and schema evolution, replication/partitioning/sharding, backup/recovery/retention, and caching and Redis.
- `examples/database-engines`: 38 tests against throwaway PostgreSQL 19, MySQL 9.7 LTS, MongoDB 9.0, and Redis 8.12 containers and bundled SQLite, including a test that runs the SQL published in the database pages; added to the CI workflow.
- Seven focused frontend standards: accessibility and semantic HTML, forms and UI states, component architecture and design systems, state management and data fetching, rendering and performance, frontend security, and responsive design and browser compatibility.
- `examples/frontend-a11y`: 40 tests (3 unit, 33 in real Chrome with axe-core, 4 React with Vitest and Testing Library) covering WCAG 2.2 checks, keyboard and focus, reflow, progressively enhanced forms, CSP, output encoding, and an open-redirect guard.
- A `frontend-examples` job in the `Validate` workflow (Node.js 22, SHA-pinned actions).
- A Vite technology guide (Vite 8.4.1, Rolldown-based) covering version and support policy, environment-variable exposure, dev-server hardening, CSP-friendly output, testing, and deployment; `examples/frontend-vite` with 9 build-output tests; and a `vite-example` CI job. The frontend baseline, React, Vue, Svelte, Next.js, rendering, and frontend security pages now link to it.
- `examples/languages`: 101 tests for TypeScript 7.0.2, JavaScript, Python, and Bash with 23 shared test vectors, strict type checks, ESLint, Ruff, mypy, and ShellCheck, plus a `language-examples` CI job.
- Go, Rust, Java, PHP, C#, and SQL examples in `examples/languages` (Go 1.26 and 1.27, Rust 1.100 and 1.90, JDK 25 with JUnit 6, PHP 8.3 with PHPUnit 12 and PHPStan max, .NET 10 with xUnit v3, SQLite), bringing the folder to 242 tests; five shared vectors (28 in total) for `null` versus missing fields and no-break spaces; and `go-example`, `rust-example`, `java-example`, `php-example`, and `dotnet-example` CI jobs plus an SQL step.
- `examples/infrastructure`: 27 tests for a hardened container image (build checks, non-root read-only run, graceful `SIGTERM`, shell-form and build-argument secret pitfalls), an nginx 1.30 reverse proxy in Docker Compose (TLS, default servers, header inheritance, limits, forwarded-header trust), actionlint and zizmor on safe and unsafe workflows and on this repository's workflow, and a hardened systemd unit (exposure score and a live run in CI); plus an `infrastructure-examples` CI job.
- Kubernetes and Terraform examples in `examples/infrastructure`, bringing it to 36 tests: restricted Pod Security admission (server dry-run with no warnings, a rejected privileged pod, an unsafe Deployment whose pods are refused), a hardened two-replica Deployment with a disruption budget, and default-deny NetworkPolicy on a kind cluster in CI; and a Terraform module (KMS-encrypted, versioned, private artifact bucket that denies plain HTTP, and a GitHub OpenID Connect deploy role limited to one repository and environment) with six `terraform test` runs against a mocked AWS provider and a lock file with hashes for every platform. The CI job installs checksum-verified Terraform 1.17.3, kind 0.33.0, and kubectl 1.37.3.
- Networking standards for TLS and certificates, and for timeouts, retries, and load balancing; `examples/networking` with 39 tests (certificate verification failures, TLS versions, mutual TLS, renewal timing, silent and slow servers, deadlines, retry safety, jitter, retry budgets, and layered retry amplification); and a `networking-examples` CI job on Python 3.12 and 3.14.
- Delivery standards for CI pipelines and supply chain, and for release and rollback; build-evidence tests in `examples/infrastructure` (reproducible digests with `SOURCE_DATE_EPOCH`, SLSA v1 provenance naming the pinned base image and commit, a build argument exposed by `mode=max` provenance, and an SBOM checked against the running image) and a Kubernetes test of a failed rollout that is stopped and undone.
- A backup and disaster-recovery standard (recovery objectives, immutable vault locks, cross-region copies, restore testing, disaster-recovery strategies, drills) and Terraform backups in `examples/infrastructure`: KMS-encrypted vaults in two regions with compliance-mode locks, a daily plan with a copy to the recovery region, and a monthly restore-testing plan, covered by seven new `terraform test` runs (13 in total).
- A Phase 8 entry in the progress tracker for later work on payments and money transactions (Panama and worldwide) and on domains, DNS, and hosting (Cloudflare, AWS, Google Cloud). Nothing in it is built yet.

### Changed

- Clarified instruction precedence and tool-safety boundaries for repository guidance.
- Extended structural validation to require and check the audit and changelog documents.
- Updated the link checker to retry range GET after a HEAD 404; direct GET verified the NIST SSDF publications page was reachable.
- Expanded the security architecture baseline, threat-modeling method, secure-coding guidance, and database, infrastructure, and security-incident controls with dated primary references.
- Added six focused security standards and linked them through the index and relevant API/FastAPI guidance; the security-only checkpoint reached 93 pages, with security reviews explicitly unvalidated.
- Added a local-only FastAPI + SQLite reference, worked threat model, negative security tests, version lock, and selected Ruff/Bandit/pip-audit quality gates; fixed the vulnerable setuptools version detected during the initial dependency audit.
- Refocused `architecture-patterns.md` on reusable implementation patterns to reduce overlap with the architecture-style catalog.
- Clarified the division between API protocol selection in architecture guidance and API implementation requirements in the backend API standard; updated the verified OpenAPI specification edition.
- Updated the index, review tracker, progress and quality records, README inventory, and required-document validation for the expanded architecture library.
- Expanded ADR guidance and its template; downgraded the materially revised architecture checklist and ADR template to draft until independent review. The validator now requires all ADR decision-impact sections.
- Expanded the AI security-review protocol to require ten explicit checks and updated the security checklist with authorization, tenant, privacy, verification, residual-risk, and human-approval gates.
- Added focused backend data-integration, background-processing, and observability standards; expanded backend/API standards and routed requested Node.js, TypeScript, NestJS, Express, Python, FastAPI, Django, PHP, Laravel, Go, Java, Spring Boot, C#, and ASP.NET Core guides through them.
- Reworked the database baseline into an entry page that routes to the focused data standards, and rewrote the PostgreSQL, MySQL, SQLite, MongoDB, and Redis guides with current version and lifecycle context (checked 2026-12-07), production readiness checklists, and tested examples. Updated the index, review tracker, progress, quality assessment, and README counts (110 pages).
- Reworked the frontend baseline into an entry page that routes to the focused frontend standards, and rewrote the React, Next.js, Vue, Angular, and Svelte guides with current version and support-policy context (checked 2026-12-07), security, testing, performance, deployment, and production readiness sections.
- Rewrote the TypeScript, JavaScript, Python, and Bash guides with current version and support context (TypeScript 7.0.2, Node.js 26/24/22 lifecycle, Python 3.15 to 3.12 support status, Bash 5.3), security, testing, deployment, and production readiness sections.
- Added OpenAPI and worker assets to structural validation requirements; preserved draft status and recorded Phase 2D review gaps, source dates, and sample limitations in the progress and review trackers.
- Rewrote the Go, Rust, Java, PHP, C#, and SQL guides with current version and support context (Go 1.27, Rust 1.100, Java 25 LTS, PHP 8.6, .NET 10 LTS and 11 STS, SQL:2023 and named engines), security, testing, deployment, and production readiness sections, each backed by the new examples.
- Rewrote the Docker, Nginx, GitHub Actions, and Linux guides with current version and support context (Docker Engine 29, nginx 1.30 stable and its new upstream keepalive default, Ubuntu 26.04 runners, Actions lockfiles and execution protections, `pull_request_target` blocked by default in public repositories, Ubuntu and Debian support dates), security, testing, deployment, and production readiness sections.
- Rewrote the delivery baseline as an entry page with requirements for every system and routing to the focused delivery standards and tool guides. The GitHub Actions guide now names `actions/attest` and its plan limits.
- Rewrote the network baseline as an entry page with flow inventory, trust zones, egress control, DNS fundamentals, a worked trust-zone, DNS, egress, TLS, timeout, and retry decision example, and a layered diagnosis runbook.
- Rewrote the infrastructure baseline as an entry page with eight requirements for every environment, controls by layer, and routing to the backup standard and the infrastructure guides. The database backup page and the Terraform guide now link to the backup and disaster-recovery standard.
- Rewrote the Kubernetes, Terraform (now "Terraform and OpenTofu"), and cloud platforms guides with current version and support context (Kubernetes 1.37, 1.36, and 1.35 with end-of-life dates, cgroup v1 refusal, ingress-nginx retirement, Terraform 1.17 and OpenTofu 1.13, provider versions, secure-by-default changes on AWS, Google Cloud, and Azure), security, testing, deployment, and production readiness sections.

### Fixed

- The Python example parser treated a JSON `null` email or display name as a missing field; the Java parser did not trim or reject U+00A0; the Go and C# bounded readers overflowed at the largest allowed limit. Each was found by a new shared vector or test.
