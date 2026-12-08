---
id: reference.authoritative-sources
status: current
owner: Documentation Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Authoritative sources

Use these as starting points, then verify the exact standard or edition relevant to the task. The edition column records what a page in this repository last checked and when; it is not a promise that the source has not changed since. Each standards page lists its own dated references; this catalog is the index across them.

## How to use sources

- **Prefer the primary source**: the standard, specification, regulation, or the project's own documentation. Use secondary sources (news reports, law-firm summaries, renderings of legal texts) only when the primary text cannot be read, and say so on the page that cites them.
- **Record the edition and the date checked** for every fact that can change (versions, deadlines, support dates, thresholds), next to the claim.
- **Drafts are not policy.** A draft, proposal, or bill can be cited as direction of travel, marked as a draft, but not as a requirement.
- **Awareness lists are not control sets.** The OWASP Top 10 lists and similar rankings help find risks; requirements come from verification standards, specifications, and the project's own risk analysis.
- **Re-check before relying on a fast-moving fact** (a runtime's support window, a provider's limit, a regulatory deadline) when it is older than the page's review date or older than six months.

## Security and software assurance

| Source | Edition and status (checked) | Used by |
| --- | --- | --- |
| [NIST SP 800-218, Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final) and [SSDF publications](https://csrc.nist.gov/projects/ssdf/publications) | v1.1 final (February 2022); v1.2 (SP 800-218 Rev. 1) initial public draft since December 2025 (2026-12-07) | [Security baseline](../06-security/security-baseline.md), [vulnerability management](../06-security/vulnerability-management.md), [security review checklist](../16-checklists/security-review.md) |
| [OWASP Top 10](https://top10.owasp.org/) | 2025 edition, including the new A10 Mishandling of Exceptional Conditions (2026-12-07) | [Security baseline](../06-security/security-baseline.md), [error handling](../02-development/error-handling.md) |
| [OWASP Application Security Verification Standard](https://asvs.owasp.org/) | 5.0.0, published 30 May 2025, 17 chapters (2026-12-07) | [Security review checklist](../16-checklists/security-review.md), [security baseline](../06-security/security-baseline.md) |
| [OWASP API Security project](https://owasp.org/www-project-api-security/) | API Security Top 10:2023 (2026-12-05) | [API security](../06-security/api-security.md) |
| [OWASP Cheat Sheet Series](https://cheatsheetseries.owasp.org/) | Living documents; cite the sheet and the date read | Security, error handling, and frontend pages |
| [NIST Digital Identity Guidelines](https://pages.nist.gov/800-63-4/) | SP 800-63-4 and 800-63B-4 final, July 2025 (2026-12-05) | [Authentication](../06-security/authentication.md) |
| [NIST Zero Trust Architecture](https://www.nist.gov/publications/zero-trust-architecture) | SP 800-207 (2020) | [Security baseline](../06-security/security-baseline.md) |
| [CISA Known Exploited Vulnerabilities catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) and [BOD 22-01](https://cisa.gov/binding-operational-directive-22-01) | Living catalog; directive of November 2021 (2026-12-07) | [Vulnerability management](../06-security/vulnerability-management.md) |
| [FIRST EPSS](https://www.first.org/epss/) and [CVSS v4.0](https://www.first.org/cvss/v4.0/specification-document) | EPSS version 4 (March 2025), daily scores; CVSS 4.0 specification document version 1.2 (2026-12-07) | [Vulnerability management](../06-security/vulnerability-management.md) |
| [PCI DSS document library](https://www.pcisecuritystandards.org/document_library/) | PCI DSS v4.0.1 (June 2024; replaced v4.0 on 2024-12-31) (2026-12-07) | [Payment card security](../06-security/payment-card-security.md) |

## Internet and web standards

| Source | Edition and status (checked) | Used by |
| --- | --- | --- |
| [IETF RFC index](https://www.rfc-editor.org/) | Check for "obsoleted by" and "updated by" before citing an RFC | All pages that cite RFCs |
| [HTTP Semantics, RFC 9110](https://www.rfc-editor.org/rfc/rfc9110) | June 2022, Internet Standard | [API design](../04-backend/api-design.md), [timeouts and retries](../09-networking/timeouts-retries-and-load-balancing.md) |
| [Problem Details for HTTP APIs, RFC 9457](https://www.rfc-editor.org/rfc/rfc9457) | July 2023, obsoletes RFC 7807 (2026-12-07) | [Error handling](../02-development/error-handling.md), [API design](../04-backend/api-design.md) |
| [TLS 1.3, RFC 8446](https://www.rfc-editor.org/rfc/rfc8446) | August 2018 | [TLS and certificates](../09-networking/tls-and-certificates.md) |
| [TLS recommendations, BCP 195](https://www.rfc-editor.org/rfc/rfc9325) | BCP 195 is now RFC 9852 (July 2026: new protocols must require TLS 1.3), RFC 9325 (2022), and RFC 8996 (2021) (2026-12-07) | [TLS and certificates](../09-networking/tls-and-certificates.md) |
| [W3C standards](https://www.w3.org/TR/) | Check maturity level (Recommendation, Candidate Recommendation, draft) | Frontend pages |
| [WCAG 2.2](https://www.w3.org/TR/WCAG22/) | W3C Recommendation, current version 12 December 2024 (2026-12-07) | [Accessibility](../03-frontend/accessibility-and-semantic-html.md) |
| [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) | 3.2.1, published 2026-09-10 (2026-12-06) | [API design](../04-backend/api-design.md) |

## Regulation and reporting

Summaries only; counsel decides what applies.

| Source | Edition and status (checked) | Used by |
| --- | --- | --- |
| [EU Cyber Resilience Act reporting](https://digital-strategy.ec.europa.eu/en/policies/cra-reporting) | Manufacturer reporting since 11 September 2026; open-source stewards from 11 December 2027 (2026-12-07) | [Vulnerability management](../06-security/vulnerability-management.md), [CI and supply chain](../07-devops/ci-and-supply-chain.md) |
| [NIS2 Directive (EU) 2022/2555](https://eur-lex.europa.eu/eli/dir/2022/2555/oj/eng) and [DORA Delegated Regulation (EU) 2025/301](https://eur-lex.europa.eu/eli/reg_del/2025/301/oj/eng) | In force; article texts read through secondary renderings because EUR-Lex did not render (2026-12-07) | [Incident management](../12-reliability-and-sre/incident-management.md) |
| [GDPR Article 33](https://gdpr-info.eu/art-33/) | In force (2026-12-07) | [Incident management](../12-reliability-and-sre/incident-management.md) |
| Panama, Law 81 of 2019 and Executive Decree 285 of 2021 | In force; read through a law-firm summary (2026-12-07) | [Regional payments](../04-backend/regional-payments.md) |

## Agent and software documentation

| Source | Edition and status (checked) | Used by |
| --- | --- | --- |
| [AGENTS.md format](https://agents.md/) | Living format | [AGENTS.md](../AGENTS.md) |
| [OpenAI Codex AGENTS.md discovery](https://developers.openai.com/codex/guides/agents-md/) | Product documentation; behavior varies by version | [CODEX.md](../CODEX.md) |
| [GitHub Copilot instruction file support](https://docs.github.com/en/copilot/reference/custom-instructions-support) and [instruction precedence](https://docs.github.com/en/copilot/concepts/prompting-and-context/custom-instructions) | Product documentation; support differs by client (checked 2026-12-08) | [Copilot adapter](../.github/copilot-instructions.md) |
| [Claude Code memory and instruction files](https://code.claude.com/docs/en/memory) | Product documentation; behavior varies by version | [CLAUDE.md](../CLAUDE.md) |
| [C4 model](https://c4model.com/) and [ADR community](https://adr.github.io/) | Living references | [Architecture decision records](../01-architecture/architecture-decision-records.md), [system design](../01-architecture/system-design.md) |

## Runtime and ecosystem sources

Versions and support windows change often; the technology guides record the versions checked (most on 2026-12-07). Use the project's own release and support pages:

- Languages: [Python](https://docs.python.org/3/) (documentation at 3.15.2 on 2026-12-07), [TypeScript](https://www.typescriptlang.org/docs/), [Go](https://go.dev/doc/), [Java](https://dev.java/learn/), [.NET](https://learn.microsoft.com/dotnet/), [PHP](https://www.php.net/manual/en/), [Rust](https://www.rust-lang.org/learn), [Node.js](https://nodejs.org/docs/latest/api/). Versions per guide: [technology standards catalog](../14-technology-standards/README.md).
- Data: [PostgreSQL](https://www.postgresql.org/docs/current/), [MySQL](https://dev.mysql.com/doc/), [SQLite](https://www.sqlite.org/docs.html), [MongoDB](https://www.mongodb.com/docs/), [Redis](https://redis.io/docs/latest/). Versions exercised: [database engine examples](../examples/database-engines/README.md).
- Infrastructure: [Kubernetes](https://kubernetes.io/docs/), [Docker](https://docs.docker.com/), [Terraform](https://developer.hashicorp.com/terraform/docs).

## Cloud, reliability, and quality

| Source | Edition and status (checked) | Used by |
| --- | --- | --- |
| [AWS Well-Architected](https://docs.aws.amazon.com/wellarchitected/latest/framework/welcome.html), [Azure Well-Architected](https://learn.microsoft.com/azure/well-architected/), [Google Cloud Architecture Framework](https://cloud.google.com/architecture/framework) | Living frameworks | [Cloud platforms](../14-technology-standards/infrastructure/cloud-platforms.md), [hosting and edge](../08-infrastructure/hosting-and-edge.md) |
| [OpenTelemetry](https://opentelemetry.io/docs/) | Specification 1.63.0, OTLP 1.12.0, semantic conventions 1.45.0 (2026-12-06); Profiles in public alpha since 26 March 2026 | [Observability](../04-backend/observability.md), [SLOs and alerting](../12-reliability-and-sre/slos-and-alerting.md), [measuring performance](../11-performance-and-scaling/measuring-performance.md) |
| [Google SRE book](https://sre.google/sre-book/table-of-contents/) and [SRE Workbook](https://sre.google/workbook/table-of-contents/) | Books (2016, 2018); stable references for SLOs, alerting, incidents, and on-call (2026-12-07) | [Reliability pages](../12-reliability-and-sre/reliability-baseline.md), [incident management](../12-reliability-and-sre/incident-management.md) |
| [Google Testing Blog](https://testing.googleblog.com/) | Dated posts; cite each post (2016, 2017, 2020 posts checked 2026-12-07) | [Testing strategy](../10-testing-and-quality/testing-strategy.md) |

## Last reviewed

2026-12-07. Editions in the tables come from the dated checks recorded on the pages listed in the "Used by" column; those checked on 2026-12-05 or 2026-12-06 were not re-read for this catalog. Review again with each page's review, and whenever a page records a new edition.
