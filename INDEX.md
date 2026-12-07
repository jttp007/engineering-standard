# Standards index

Read AGENTS.md, then route by the work being changed. Each link is scoped; do not load every document by default.

Check document status in its front matter. Current pages are approved guidance. Draft pages are working material pending review and must not be represented as approved organizational policy.

## Task routing

| Task | Start with | Then consult |
| --- | --- | --- |
| Any code or documentation change | 15-ai-agent-protocols/universal-agent-protocol.md | 00-foundations/engineering-principles.md; 00-foundations/definition-of-done.md |
| New product, feature, or system | 15-ai-agent-protocols/planning-protocol.md | 15-ai-agent-protocols/architecture-design-protocol.md for significant design; 16-checklists/project-startup.md; 01-architecture/architecture-decision-records.md |
| Significant system or architecture change | 15-ai-agent-protocols/architecture-design-protocol.md | 01-architecture/system-design.md; 16-checklists/architecture-review.md; 01-architecture/architecture-decision-records.md |
| Schema, query, migration, or other database change | 05-databases/database-baseline.md | The focused data standard it routes to; the engine guide in 14-technology-standards/databases/ |
| Implementing a change | 15-ai-agent-protocols/implementation-protocol.md | 02-development/documentation-standard.md; relevant topic standards |
| Reviewing a change | 15-ai-agent-protocols/code-review-protocol.md | 16-checklists/code-review.md |
| Security-sensitive work | 15-ai-agent-protocols/security-review-protocol.md | 16-checklists/security-review.md; 06-security/security-baseline.md; threat modeling, authentication, authorization, API, secrets, vulnerability, and testing standards as applicable |
| Payments, money, or card data | 04-backend/payment-integration.md | 04-backend/money-and-ledgers.md; 06-security/payment-card-security.md; 04-backend/regional-payments.md for a specific market (Panama and others); 15-ai-agent-protocols/security-review-protocol.md for changes to checkout or card handling |
| Debugging an incident or defect | 15-ai-agent-protocols/debugging-protocol.md | 12-reliability-and-sre/incident-management.md; 16-checklists/incident-response.md |
| Autonomous task execution | 15-ai-agent-protocols/autonomous-execution.md | README.md precedence; relevant task protocol |
| Proposing or updating a standard | CONTRIBUTING.md | 18-reference/documentation-standard.md; 18-reference/validation-and-self-assessment.md |
| Auditing standards or tracking review readiness | QUALITY_ASSESSMENT.md | REVIEW_TRACKER.md; PROGRESS.md |
| Maintaining repository releases and changes | CONTRIBUTING.md | CHANGELOG.md; PROGRESS.md |

## Topic library

| Area | Documents |
| --- | --- |
| Foundations | [Principles](00-foundations/engineering-principles.md), [philosophy](00-foundations/engineering-philosophy.md), [definition of done](00-foundations/definition-of-done.md), [decision making](00-foundations/decision-making.md), [maturity](00-foundations/engineering-maturity.md) |
| Architecture | [System design](01-architecture/system-design.md), [architecture principles](01-architecture/architecture-principles.md), [architecture styles](01-architecture/architecture-styles.md), [DDD](01-architecture/domain-driven-design.md), [distributed systems](01-architecture/distributed-systems.md), [API and integration architecture](01-architecture/api-integration-architecture.md), [reference architectures](01-architecture/reference-architectures.md), [patterns](01-architecture/architecture-patterns.md), [ADRs](01-architecture/architecture-decision-records.md), [architecture design protocol](15-ai-agent-protocols/architecture-design-protocol.md) |
| Development | [Coding standard](02-development/coding-standard.md), [error handling](02-development/error-handling.md), [type safety](02-development/type-safety.md), [documentation](02-development/documentation-standard.md), [refactoring](02-development/refactoring.md) |
| Frontend | [Frontend baseline (start here)](03-frontend/frontend-baseline.md), [accessibility and semantic HTML](03-frontend/accessibility-and-semantic-html.md), [forms and UI states](03-frontend/forms-and-ui-states.md), [component architecture and design systems](03-frontend/component-architecture-and-design-systems.md), [state management and data fetching](03-frontend/state-management-and-data-fetching.md), [rendering and performance](03-frontend/rendering-and-performance.md), [frontend security](03-frontend/frontend-security.md), [responsive design and browser compatibility](03-frontend/responsive-design-and-browser-compatibility.md), [Vite build tooling](14-technology-standards/frontend/vite.md), executable examples ([accessibility, forms, security](examples/frontend-a11y/README.md); [Vite build](examples/frontend-vite/README.md)) |
| Backend and APIs | [Backend baseline](04-backend/backend-baseline.md), [API design](04-backend/api-design.md), [data integration](04-backend/data-integration.md), [background processing](04-backend/background-processing.md), [observability](04-backend/observability.md), [API and integration architecture](01-architecture/api-integration-architecture.md) |
| Data | [Database baseline (start here)](05-databases/database-baseline.md), [data modeling and integrity](05-databases/data-modeling-and-integrity.md), [transactions and concurrency](05-databases/transactions-and-concurrency.md), [indexing and query performance](05-databases/indexing-and-query-performance.md), [migrations and schema evolution](05-databases/migrations-and-schema-evolution.md), [replication, partitioning, and sharding](05-databases/replication-partitioning-and-sharding.md), [backup, recovery, and retention](05-databases/backup-recovery-and-retention.md), [caching and Redis](05-databases/caching-and-redis.md) |
| Security | [Security architecture baseline](06-security/security-baseline.md), [threat modeling](06-security/threat-modeling.md), [authentication](06-security/authentication.md), [authorization](06-security/authorization.md), [API security](06-security/api-security.md), [secrets management](06-security/secrets-management.md), [vulnerability management](06-security/vulnerability-management.md), [security testing](06-security/security-testing.md) |
| Delivery and infrastructure | [Delivery baseline (start here)](07-devops/delivery-baseline.md), [CI pipelines and supply chain](07-devops/ci-and-supply-chain.md), [release and rollback](07-devops/release-and-rollback.md), [infrastructure baseline](08-infrastructure/infrastructure-baseline.md), [backup and disaster recovery](08-infrastructure/backup-and-disaster-recovery.md), [hosting and edge](08-infrastructure/hosting-and-edge.md) (Cloudflare, AWS, Google Cloud), [infrastructure examples](examples/infrastructure/README.md) |
| Networking | [Network baseline (start here)](09-networking/network-baseline.md), [TLS and certificates](09-networking/tls-and-certificates.md), [timeouts, retries, and load balancing](09-networking/timeouts-retries-and-load-balancing.md), [networking examples](examples/networking/README.md) |
| Domains, DNS, and email authentication | [Domains and DNS](09-networking/domains-and-dns.md) (registration, locks, DNSSEC, CAA, dangling records), [email domain authentication](09-networking/email-domain-authentication.md) (SPF, DKIM, DMARC, sender rules), [DNS and email-authentication examples](examples/dns/README.md), [Route 53 module](examples/infrastructure/terraform-dns/main.tf) |
| Payments and money | [Payment integration](04-backend/payment-integration.md) (provider integration, lifecycle, idempotency, webhooks, refunds, reconciliation), [money and ledgers](04-backend/money-and-ledgers.md) (minor units, ISO 4217, rounding, allocation, conversion, double-entry ledgers), [payment card security](06-security/payment-card-security.md) (PCI DSS scope, SAQ A, payment-page scripts, tokens, 3-D Secure), [regional payment methods and rules](04-backend/regional-payments.md) (Panama in depth; EU, UK, US, Brazil, Mexico, Colombia), [payments examples](examples/payments/README.md) |
| Testing and quality | [Testing strategy](10-testing-and-quality/testing-strategy.md) |
| Performance and scale | [Performance baseline](11-performance-and-scaling/performance-baseline.md) |
| Reliability | [Reliability baseline](12-reliability-and-sre/reliability-baseline.md), [incident management](12-reliability-and-sre/incident-management.md) |
| Collaboration | [Git and change management](13-git-and-workflows/git-and-change-management.md) |
| Technology-specific standards | [Technology standards catalog](14-technology-standards/README.md); [language examples](examples/languages/README.md); [infrastructure examples](examples/infrastructure/README.md); phase status in [PROGRESS.md](PROGRESS.md) |
| Local reference implementation | [Secure FastAPI + SQLite backend examples and tests](examples/secure-fastapi/README.md), [worked threat model](examples/secure-fastapi/THREAT_MODEL.md), [local security check script](examples/secure-fastapi/scripts/check.ps1), and [worker implementation](examples/secure-fastapi/src/secure_fastapi_demo/worker.py); [database engine examples and tests](examples/database-engines/README.md) for PostgreSQL, MySQL, SQLite, MongoDB, and Redis |
| Checklists | [Project startup](16-checklists/project-startup.md), [architecture review](16-checklists/architecture-review.md), [code review](16-checklists/code-review.md), [security review](16-checklists/security-review.md), [release readiness](16-checklists/release-readiness.md), [incident response](16-checklists/incident-response.md) |
| Templates | [ADR](17-templates/architecture-decision-record.md), [technical specification](17-templates/technical-specification.md), [pull request](17-templates/pull-request.md), [postmortem](17-templates/incident-postmortem.md), [threat model](17-templates/threat-model.md), [test plan](17-templates/test-plan.md) |
| References and governance | [Glossary](18-reference/glossary.md), [authoritative sources](18-reference/authoritative-sources.md), [documentation standard](18-reference/documentation-standard.md), [validation and self-assessment](18-reference/validation-and-self-assessment.md) |
| Repository audit and maintenance | [Quality assessment](QUALITY_ASSESSMENT.md), [review tracker](REVIEW_TRACKER.md), [changelog](CHANGELOG.md) |

## Applicability and precedence

The universal hierarchy is in README.md. A topic page may add stricter controls where risk warrants it, but may not silently contradict a higher-priority constraint. If two pages disagree, cite both, follow the higher-level rule, and open a standards change with a proposed resolution.

## Retrieval rule for agents

Load this index and the universal protocol first. Select the narrowest applicable standards by task routing. Follow links one level deeper only when needed. Summarize relevant rules in the implementation plan instead of copying entire documents into context.
