#!/usr/bin/env python3
"""Validate repository structure and Markdown metadata/links using only stdlib."""

from __future__ import annotations

import datetime as dt
import re
import sys
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
DOC_DIRS = [f"{number:02d}-{name}" for number, name in [
    (0, "foundations"), (1, "architecture"), (2, "development"),
    (3, "frontend"), (4, "backend"), (5, "databases"),
    (6, "security"), (7, "devops"), (8, "infrastructure"),
    (9, "networking"), (10, "testing-and-quality"),
    (11, "performance-and-scaling"), (12, "reliability-and-sre"),
    (13, "git-and-workflows"), (14, "technology-standards"),
    (15, "ai-agent-protocols"), (16, "checklists"), (17, "templates"),
    (18, "reference"),
]]
REQUIRED_ROOT_FILES = [
    "README.md", "AGENTS.md", "CLAUDE.md", "CODEX.md",
    "CONTRIBUTING.md", "INDEX.md", "PROGRESS.md", "QUALITY_ASSESSMENT.md",
    "REVIEW_TRACKER.md", "CHANGELOG.md", "LICENSE",
]
REQUIRED_DOCS = [
    "00-foundations/engineering-principles.md",
    "06-security/authentication.md",
    "06-security/authorization.md",
    "06-security/api-security.md",
    "06-security/secrets-management.md",
    "06-security/vulnerability-management.md",
    "06-security/security-testing.md",
    "06-security/payment-card-security.md",
    "01-architecture/architecture-principles.md",
    "02-development/error-handling.md",
    "02-development/coding-standard.md",
    "02-development/type-safety.md",
    "02-development/refactoring.md",
    "01-architecture/architecture-styles.md",
    "01-architecture/system-design.md",
    "01-architecture/api-integration-architecture.md",
    "01-architecture/reference-architectures.md",
    "01-architecture/domain-driven-design.md",
    "01-architecture/distributed-systems.md",
    "03-frontend/accessibility-and-semantic-html.md",
    "03-frontend/forms-and-ui-states.md",
    "03-frontend/component-architecture-and-design-systems.md",
    "03-frontend/state-management-and-data-fetching.md",
    "03-frontend/rendering-and-performance.md",
    "03-frontend/frontend-security.md",
    "03-frontend/responsive-design-and-browser-compatibility.md",
    "04-backend/backend-baseline.md",
    "04-backend/api-design.md",
    "04-backend/data-integration.md",
    "04-backend/background-processing.md",
    "04-backend/observability.md",
    "04-backend/payment-integration.md",
    "04-backend/money-and-ledgers.md",
    "04-backend/regional-payments.md",
    "05-databases/database-baseline.md",
    "05-databases/data-modeling-and-integrity.md",
    "05-databases/transactions-and-concurrency.md",
    "05-databases/indexing-and-query-performance.md",
    "05-databases/migrations-and-schema-evolution.md",
    "05-databases/replication-partitioning-and-sharding.md",
    "05-databases/backup-recovery-and-retention.md",
    "05-databases/caching-and-redis.md",
    "07-devops/delivery-baseline.md",
    "07-devops/ci-and-supply-chain.md",
    "07-devops/release-and-rollback.md",
    "08-infrastructure/infrastructure-baseline.md",
    "08-infrastructure/backup-and-disaster-recovery.md",
    "08-infrastructure/hosting-and-edge.md",
    "09-networking/network-baseline.md",
    "09-networking/tls-and-certificates.md",
    "09-networking/timeouts-retries-and-load-balancing.md",
    "09-networking/domains-and-dns.md",
    "09-networking/email-domain-authentication.md",
    "10-testing-and-quality/testing-strategy.md",
    "11-performance-and-scaling/performance-baseline.md",
    "11-performance-and-scaling/measuring-performance.md",
    "11-performance-and-scaling/capacity-planning.md",
    "12-reliability-and-sre/reliability-baseline.md",
    "12-reliability-and-sre/slos-and-alerting.md",
    "12-reliability-and-sre/overload-and-degradation.md",
    "12-reliability-and-sre/incident-management.md",
    "15-ai-agent-protocols/architecture-design-protocol.md",
    "15-ai-agent-protocols/universal-agent-protocol.md",
    "18-reference/documentation-standard.md",
    "18-reference/validation-and-self-assessment.md",
]
REQUIRED_EXAMPLE_FILES = [
    "examples/secure-fastapi/README.md",
    "examples/secure-fastapi/THREAT_MODEL.md",
    "examples/secure-fastapi/pyproject.toml",
    "examples/secure-fastapi/requirements.lock",
    "examples/secure-fastapi/src/secure_fastapi_demo/__init__.py",
    "examples/secure-fastapi/src/secure_fastapi_demo/app.py",
    "examples/secure-fastapi/src/secure_fastapi_demo/database.py",
    "examples/secure-fastapi/src/secure_fastapi_demo/security.py",
    "examples/secure-fastapi/src/secure_fastapi_demo/seed.py",
    "examples/secure-fastapi/src/secure_fastapi_demo/worker.py",
    "examples/secure-fastapi/tests/test_security.py",
    "examples/secure-fastapi/openapi.json",
    "examples/secure-fastapi/scripts/check.ps1",
    "examples/secure-fastapi/scripts/export_openapi.py",
    "examples/database-engines/README.md",
    "examples/database-engines/pyproject.toml",
    "examples/database-engines/requirements.lock",
    "examples/database-engines/scripts/engines.sh",
    "examples/database-engines/tests/conftest.py",
    "examples/database-engines/tests/test_doc_snippets.py",
    "examples/database-engines/tests/test_postgresql.py",
    "examples/database-engines/tests/test_mysql.py",
    "examples/database-engines/tests/test_sqlite.py",
    "examples/database-engines/tests/test_mongodb.py",
    "examples/database-engines/tests/test_redis.py",
    "starter-kit/README.md",
    "starter-kit/new_project.py",
    "starter-kit/stacks.json",
    "starter-kit/template/AGENTS.md.tmpl",
    "starter-kit/template/CLAUDE.md.tmpl",
    "starter-kit/template/.github/copilot-instructions.md.tmpl",
    "starter-kit/template/.github/pull_request_template.md.tmpl",
    "starter-kit/template/.github/workflows/ci.yml.tmpl",
    "starter-kit/tests/test_new_project.py",
    "examples/database-replication/README.md",
    "examples/database-replication/pyproject.toml",
    "examples/database-replication/requirements.in",
    "examples/database-replication/requirements.lock",
    "examples/database-replication/replab/__init__.py",
    "examples/database-replication/replab/docker.py",
    "examples/database-replication/replab/pg.py",
    "examples/database-replication/replab/mongo.py",
    "examples/database-replication/tests/conftest.py",
    "examples/database-replication/tests/test_pg_replication.py",
    "examples/database-replication/tests/test_pg_failover.py",
    "examples/database-replication/tests/test_pg_partitioning.py",
    "examples/database-replication/tests/test_mongo_replica_set.py",
    "examples/database-replication/tests/test_mongo_sharding.py",
    "examples/frontend-a11y/README.md",
    "examples/frontend-a11y/package.json",
    "examples/frontend-a11y/package-lock.json",
    "examples/frontend-a11y/playwright.config.mjs",
    "examples/frontend-a11y/vitest.config.mjs",
    "examples/frontend-a11y/src/html.mjs",
    "examples/frontend-a11y/src/pages.mjs",
    "examples/frontend-a11y/src/redirect.mjs",
    "examples/frontend-a11y/src/server.mjs",
    "examples/frontend-a11y/src/validate.mjs",
    "examples/frontend-a11y/public/app.js",
    "examples/frontend-a11y/public/app.css",
    "examples/frontend-a11y/react/SignupForm.jsx",
    "examples/frontend-a11y/tests/unit/units.test.mjs",
    "examples/frontend-a11y/tests/e2e/accessibility.spec.mjs",
    "examples/frontend-a11y/tests/e2e/forms.spec.mjs",
    "examples/frontend-a11y/tests/e2e/security.spec.mjs",
    "examples/frontend-a11y/tests/e2e/responsive.spec.mjs",
    "examples/frontend-a11y/tests/react/SignupForm.test.jsx",
    "examples/frontend-vite/README.md",
    "examples/frontend-vite/package.json",
    "examples/frontend-vite/package-lock.json",
    "examples/frontend-vite/vite.config.mjs",
    "examples/frontend-vite/index.html",
    "examples/frontend-vite/src/main.jsx",
    "examples/frontend-vite/src/config.js",
    "examples/frontend-vite/src/Settings.jsx",
    "examples/frontend-vite/scripts/check-budget.mjs",
    "examples/frontend-vite/tests/build.test.mjs",
    "examples/languages/README.md",
    "examples/languages/vectors/create-user.json",
    "examples/languages/typescript/package.json",
    "examples/languages/typescript/package-lock.json",
    "examples/languages/typescript/tsconfig.json",
    "examples/languages/typescript/src/parse.ts",
    "examples/languages/typescript/src/http.ts",
    "examples/languages/typescript/tests/parse.test.ts",
    "examples/languages/typescript/tests/http.test.ts",
    "examples/languages/javascript/package.json",
    "examples/languages/javascript/package-lock.json",
    "examples/languages/javascript/eslint.config.js",
    "examples/languages/javascript/jsconfig.json",
    "examples/languages/javascript/src/parse.js",
    "examples/languages/javascript/src/merge.js",
    "examples/languages/javascript/tests/parse.test.js",
    "examples/languages/javascript/tests/merge.test.js",
    "examples/languages/python/pyproject.toml",
    "examples/languages/python/requirements.in",
    "examples/languages/python/requirements.lock",
    "examples/languages/python/src/langdemo/parse.py",
    "examples/languages/python/src/langdemo/quantity.py",
    "examples/languages/python/src/langdemo/subprocess_safe.py",
    "examples/languages/python/tests/test_parse.py",
    "examples/languages/python/tests/test_boundaries.py",
    "examples/languages/bash/scripts/archive_dir.sh",
    "examples/languages/bash/tests/run_tests.sh",
    "examples/languages/go/go.mod",
    "examples/languages/go/parse.go",
    "examples/languages/go/fetch.go",
    "examples/languages/go/parse_test.go",
    "examples/languages/rust/Cargo.toml",
    "examples/languages/rust/Cargo.lock",
    "examples/languages/rust/src/lib.rs",
    "examples/languages/rust/tests/vectors.rs",
    "examples/languages/java/pom.xml",
    "examples/languages/java/src/main/java/example/langdemo/CreateUserParser.java",
    "examples/languages/java/src/main/java/example/langdemo/BoundedReader.java",
    "examples/languages/java/src/test/java/example/langdemo/CreateUserParserTest.java",
    "examples/languages/java/src/test/java/example/langdemo/BoundedReaderTest.java",
    "examples/languages/php/composer.json",
    "examples/languages/php/composer.lock",
    "examples/languages/php/phpstan.neon",
    "examples/languages/php/phpunit.xml",
    "examples/languages/php/src/CreateUserParser.php",
    "examples/languages/php/tests/CreateUserParserTest.php",
    "examples/languages/csharp/global.json",
    "examples/languages/csharp/LangDemo.slnx",
    "examples/languages/csharp/LangDemo/LangDemo.csproj",
    "examples/languages/csharp/LangDemo/CreateUserParser.cs",
    "examples/languages/csharp/LangDemo/BoundedReader.cs",
    "examples/languages/csharp/LangDemo.Tests/LangDemo.Tests.csproj",
    "examples/languages/csharp/LangDemo.Tests/CreateUserParserTests.cs",
    "examples/languages/sql/pyproject.toml",
    "examples/languages/sql/schema.sql",
    "examples/languages/sql/queries.sql",
    "examples/languages/sql/tests/test_sql.py",
    "examples/infrastructure/README.md",
    "examples/infrastructure/pyproject.toml",
    "examples/infrastructure/requirements.in",
    "examples/infrastructure/requirements.lock",
    "examples/infrastructure/docker/Dockerfile",
    "examples/infrastructure/docker/.dockerignore",
    "examples/infrastructure/docker/app/server.py",
    "examples/infrastructure/nginx/nginx.conf",
    "examples/infrastructure/nginx/compose.yaml",
    "examples/infrastructure/nginx/snippets/security-headers.conf",
    "examples/infrastructure/nginx/snippets/proxy.conf",
    "examples/infrastructure/github-actions/good.yml",
    "examples/infrastructure/github-actions/bad.yml",
    "examples/infrastructure/linux/demo.service",
    "examples/infrastructure/linux/demo-baseline.service",
    "examples/infrastructure/kubernetes/namespace.yaml",
    "examples/infrastructure/kubernetes/app.yaml",
    "examples/infrastructure/kubernetes/network-policy.yaml",
    "examples/infrastructure/terraform/versions.tf",
    "examples/infrastructure/terraform/variables.tf",
    "examples/infrastructure/terraform/main.tf",
    "examples/infrastructure/terraform/outputs.tf",
    "examples/infrastructure/terraform/.terraform.lock.hcl",
    "examples/infrastructure/terraform/tests/secure_defaults.tftest.hcl",
    "examples/infrastructure/terraform/backup.tf",
    "examples/infrastructure/terraform/tests/backups.tftest.hcl",
    "examples/infrastructure/tests/conftest.py",
    "examples/infrastructure/tests/test_docker.py",
    "examples/infrastructure/tests/test_nginx.py",
    "examples/infrastructure/tests/test_workflows.py",
    "examples/infrastructure/tests/test_systemd.py",
    "examples/infrastructure/tests/test_kubernetes.py",
    "examples/infrastructure/tests/test_terraform.py",
    "examples/infrastructure/tests/test_supply_chain.py",
    "examples/networking/README.md",
    "examples/networking/pyproject.toml",
    "examples/networking/requirements.in",
    "examples/networking/requirements.lock",
    "examples/networking/netlab/__init__.py",
    "examples/networking/netlab/certs.py",
    "examples/networking/netlab/tls.py",
    "examples/networking/netlab/timeouts.py",
    "examples/networking/netlab/retry.py",
    "examples/networking/netlab/servers.py",
    "examples/networking/tests/conftest.py",
    "examples/networking/tests/test_tls.py",
    "examples/networking/tests/test_timeouts.py",
    "examples/networking/tests/test_retries.py",
    "examples/dns/README.md",
    "examples/dns/pyproject.toml",
    "examples/dns/requirements.in",
    "examples/dns/requirements.lock",
    "examples/dns/dnslab/__init__.py",
    "examples/dns/dnslab/records.py",
    "examples/dns/dnslab/spf.py",
    "examples/dns/dnslab/dmarc.py",
    "examples/dns/dnslab/dkim_keys.py",
    "examples/dns/dnslab/caa.py",
    "examples/dns/dnslab/dnssec_checks.py",
    "examples/dns/dnslab/hygiene.py",
    "examples/dns/tests/conftest.py",
    "examples/dns/tests/zones/example.com.zone",
    "examples/dns/tests/zones/example.net.zone",
    "examples/dns/tests/test_spf.py",
    "examples/dns/tests/test_dmarc.py",
    "examples/dns/tests/test_dkim.py",
    "examples/dns/tests/test_caa.py",
    "examples/dns/tests/test_dnssec.py",
    "examples/dns/tests/test_hygiene.py",
    "examples/infrastructure/terraform-dns/main.tf",
    "examples/infrastructure/terraform-dns/variables.tf",
    "examples/infrastructure/terraform-dns/outputs.tf",
    "examples/infrastructure/terraform-dns/versions.tf",
    "examples/infrastructure/terraform-dns/.terraform.lock.hcl",
    "examples/infrastructure/terraform-dns/tests/domain.tftest.hcl",
    "examples/infrastructure/terraform-site/main.tf",
    "examples/infrastructure/terraform-site/variables.tf",
    "examples/infrastructure/terraform-site/outputs.tf",
    "examples/infrastructure/terraform-site/versions.tf",
    "examples/infrastructure/terraform-site/.terraform.lock.hcl",
    "examples/infrastructure/terraform-site/tests/site.tftest.hcl",
    "examples/payments/README.md",
    "examples/payments/pyproject.toml",
    "examples/payments/requirements.in",
    "examples/payments/requirements.lock",
    "examples/payments/paylab/__init__.py",
    "examples/payments/paylab/money.py",
    "examples/payments/paylab/ledger.py",
    "examples/payments/paylab/payment.py",
    "examples/payments/paylab/idempotency.py",
    "examples/payments/paylab/webhooks.py",
    "examples/payments/paylab/reconcile.py",
    "examples/payments/paylab/cards.py",
    "examples/payments/paylab/identifiers.py",
    "examples/payments/paylab/emv_qr.py",
    "examples/payments/tests/__init__.py",
    "examples/payments/tests/test_money.py",
    "examples/payments/tests/test_ledger.py",
    "examples/payments/tests/test_payment.py",
    "examples/payments/tests/test_idempotency.py",
    "examples/payments/tests/test_webhooks.py",
    "examples/payments/tests/test_reconcile.py",
    "examples/payments/tests/test_cards.py",
    "examples/payments/tests/test_identifiers.py",
    "examples/payments/tests/test_emv_qr.py",
    "examples/reliability/README.md",
    "examples/reliability/pyproject.toml",
    "examples/reliability/requirements.in",
    "examples/reliability/requirements.lock",
    "examples/reliability/rel/__init__.py",
    "examples/reliability/rel/slo.py",
    "examples/reliability/rel/simulation.py",
    "examples/reliability/rel/overload.py",
    "examples/reliability/rel/server.py",
    "examples/reliability/tests/__init__.py",
    "examples/reliability/tests/test_slo.py",
    "examples/reliability/tests/test_simulation.py",
    "examples/reliability/tests/test_overload.py",
    "examples/reliability/tests/test_server.py",
    "examples/performance/README.md",
    "examples/performance/pyproject.toml",
    "examples/performance/requirements.in",
    "examples/performance/requirements.lock",
    "examples/performance/perf/__init__.py",
    "examples/performance/perf/histogram.py",
    "examples/performance/perf/loadgen.py",
    "examples/performance/perf/queueing.py",
    "examples/performance/perf/usl.py",
    "examples/performance/perf/compare.py",
    "examples/performance/tests/__init__.py",
    "examples/performance/tests/test_histogram.py",
    "examples/performance/tests/test_loadgen.py",
    "examples/performance/tests/test_queueing.py",
    "examples/performance/tests/test_usl.py",
    "examples/performance/tests/test_compare.py",
    "examples/testing/README.md",
    "examples/testing/pyproject.toml",
    "examples/testing/requirements.in",
    "examples/testing/requirements.lock",
    "examples/testing/qa/__init__.py",
    "examples/testing/qa/intervals.py",
    "examples/testing/qa/flaky.py",
    "examples/testing/qa/contract.py",
    "examples/testing/qa/mutation.py",
    "examples/testing/tests/__init__.py",
    "examples/testing/tests/conftest.py",
    "examples/testing/tests/test_intervals.py",
    "examples/testing/tests/test_flaky.py",
    "examples/testing/tests/test_contract.py",
    "examples/testing/tests/test_mutation.py",
    "examples/testing/tests/fixtures/shop/discount.py",
    "examples/testing/tests/fixtures/shop/check_weak.py",
    "examples/testing/tests/fixtures/shop/check_strong.py",
    "examples/testing/tests/fixtures/shop/pytest.ini",
    "examples/error-handling/README.md",
    "examples/error-handling/pyproject.toml",
    "examples/error-handling/requirements.in",
    "examples/error-handling/requirements.lock",
    "examples/error-handling/errs/__init__.py",
    "examples/error-handling/errs/domain.py",
    "examples/error-handling/errs/problem.py",
    "examples/error-handling/errs/boundary.py",
    "examples/error-handling/errs/redact.py",
    "examples/error-handling/errs/operations.py",
    "examples/error-handling/tests/__init__.py",
    "examples/error-handling/tests/test_problem.py",
    "examples/error-handling/tests/test_redact.py",
    "examples/error-handling/tests/test_boundary.py",
    "examples/error-handling/tests/test_operations.py",
    "examples/vulnerability-triage/README.md",
    "examples/vulnerability-triage/pyproject.toml",
    "examples/vulnerability-triage/requirements.in",
    "examples/vulnerability-triage/requirements.lock",
    "examples/vulnerability-triage/vuln/__init__.py",
    "examples/vulnerability-triage/vuln/findings.py",
    "examples/vulnerability-triage/vuln/vex.py",
    "examples/vulnerability-triage/vuln/priority.py",
    "examples/vulnerability-triage/vuln/deadlines.py",
    "examples/vulnerability-triage/tests/__init__.py",
    "examples/vulnerability-triage/tests/test_findings.py",
    "examples/vulnerability-triage/tests/test_vex.py",
    "examples/vulnerability-triage/tests/test_priority.py",
    "examples/vulnerability-triage/tests/test_deadlines.py",
    "examples/background-jobs/README.md",
    "examples/background-jobs/pyproject.toml",
    "examples/background-jobs/requirements.in",
    "examples/background-jobs/requirements.lock",
    "examples/background-jobs/jobs/__init__.py",
    "examples/background-jobs/jobs/db.py",
    "examples/background-jobs/jobs/queue.py",
    "examples/background-jobs/jobs/worker.py",
    "examples/background-jobs/jobs/outbox.py",
    "examples/background-jobs/jobs/schedule.py",
    "examples/background-jobs/tests/__init__.py",
    "examples/background-jobs/tests/conftest.py",
    "examples/background-jobs/tests/test_db.py",
    "examples/background-jobs/tests/test_queue.py",
    "examples/background-jobs/tests/test_worker.py",
    "examples/background-jobs/tests/test_outbox.py",
    "examples/background-jobs/tests/test_schedule.py",
    "examples/observability/README.md",
    "examples/observability/pyproject.toml",
    "examples/observability/requirements.in",
    "examples/observability/requirements.lock",
    "examples/observability/obs/__init__.py",
    "examples/observability/obs/telemetry.py",
    "examples/observability/obs/propagation.py",
    "examples/observability/obs/logs.py",
    "examples/observability/obs/app.py",
    "examples/observability/obs/worker.py",
    "examples/observability/tests/__init__.py",
    "examples/observability/tests/conftest.py",
    "examples/observability/tests/test_propagation.py",
    "examples/observability/tests/test_logs.py",
    "examples/observability/tests/test_app.py",
    "examples/observability/tests/test_worker.py",
    "examples/observability/tests/test_telemetry.py",
    "examples/development/README.md",
    "examples/development/pyproject.toml",
    "examples/development/requirements.in",
    "examples/development/requirements.lock",
    "examples/development/dev/__init__.py",
    "examples/development/dev/domain.py",
    "examples/development/dev/config.py",
    "examples/development/dev/secure.py",
    "examples/development/dev/refactor.py",
    "examples/development/tests/__init__.py",
    "examples/development/tests/golden_cases.py",
    "examples/development/tests/golden/shipping.json",
    "examples/development/tests/test_domain.py",
    "examples/development/tests/test_config.py",
    "examples/development/tests/test_secure.py",
    "examples/development/tests/test_refactor.py",
    "examples/development/tests/test_type_checker.py",
    "examples/python-web/README.md",
    "examples/python-web/pyproject.toml",
    "examples/python-web/requirements.in",
    "examples/python-web/requirements.lock",
    "examples/python-web/manage.py",
    "examples/python-web/fastapi_app/__init__.py",
    "examples/python-web/fastapi_app/app.py",
    "examples/python-web/django_app/__init__.py",
    "examples/python-web/django_app/apps.py",
    "examples/python-web/django_app/forms.py",
    "examples/python-web/django_app/models.py",
    "examples/python-web/django_app/settings.py",
    "examples/python-web/django_app/settings_production.py",
    "examples/python-web/django_app/urls.py",
    "examples/python-web/django_app/views.py",
    "examples/python-web/django_app/migrations/__init__.py",
    "examples/python-web/django_app/migrations/0001_initial.py",
    "examples/python-web/django_app/templates/notes/detail.html",
    "examples/python-web/django_app/templates/notes/new.html",
    "examples/python-web/tests/__init__.py",
    "examples/python-web/tests/test_fastapi_app.py",
    "examples/python-web/tests/test_django_app.py",
    "examples/node-web/README.md",
    "examples/node-web/package.json",
    "examples/node-web/package-lock.json",
    "examples/node-web/tsconfig.json",
    "examples/node-web/src/express/app.ts",
    "examples/node-web/src/express/main.ts",
    "examples/node-web/src/express/rate-limit.ts",
    "examples/node-web/src/nest/app.module.ts",
    "examples/node-web/src/nest/auth.ts",
    "examples/node-web/src/nest/config.ts",
    "examples/node-web/src/nest/create-app.ts",
    "examples/node-web/src/nest/health.controller.ts",
    "examples/node-web/src/nest/main.ts",
    "examples/node-web/src/nest/problem.filter.ts",
    "examples/node-web/src/nest/projects.controller.ts",
    "examples/node-web/src/nest/require-json.middleware.ts",
    "examples/node-web/src/shared/auth.ts",
    "examples/node-web/src/shared/config.ts",
    "examples/node-web/src/shared/http.ts",
    "examples/node-web/src/shared/log.ts",
    "examples/node-web/src/shared/problems.ts",
    "examples/node-web/src/shared/projects.ts",
    "examples/node-web/src/shared/schemas.ts",
    "examples/node-web/src/shared/server.ts",
    "examples/node-web/src/shared/upstream.ts",
    "examples/node-web/tests/contract.test.ts",
    "examples/node-web/tests/express.test.ts",
    "examples/node-web/tests/helpers.ts",
    "examples/node-web/tests/nest.test.ts",
    "examples/node-web/tests/process.test.ts",
    "examples/node-web/tests/server.test.ts",
    "examples/node-web/tests/units.test.ts",
    "examples/go-service/README.md",
    "examples/go-service/cmd/projects/main.go",
    "examples/go-service/cmd/projects/main_test.go",
    "examples/go-service/go.mod",
    "examples/go-service/internal/auth/auth.go",
    "examples/go-service/internal/auth/auth_test.go",
    "examples/go-service/internal/config/config.go",
    "examples/go-service/internal/config/config_test.go",
    "examples/go-service/internal/httpapi/contract_test.go",
    "examples/go-service/internal/httpapi/decode.go",
    "examples/go-service/internal/httpapi/decode_test.go",
    "examples/go-service/internal/httpapi/handler.go",
    "examples/go-service/internal/httpapi/helpers_test.go",
    "examples/go-service/internal/httpapi/limits_test.go",
    "examples/go-service/internal/httpapi/middleware.go",
    "examples/go-service/internal/httpapi/middleware_test.go",
    "examples/go-service/internal/httpapi/problem.go",
    "examples/go-service/internal/projects/store.go",
    "examples/go-service/internal/projects/store_test.go",
    "examples/go-service/internal/rates/client.go",
    "examples/go-service/internal/rates/client_test.go",
    "examples/go-service/internal/server/server.go",
    "examples/go-service/internal/server/server_test.go",
    "examples/spring-boot/README.md",
    "examples/spring-boot/pom.xml",
    "examples/spring-boot/src/main/java/example/projects/ProjectsApplication.java",
    "examples/spring-boot/src/main/java/example/projects/config/ServiceProperties.java",
    "examples/spring-boot/src/main/java/example/projects/config/StrictJson.java",
    "examples/spring-boot/src/main/java/example/projects/rates/RatesClient.java",
    "examples/spring-boot/src/main/java/example/projects/rates/UpstreamException.java",
    "examples/spring-boot/src/main/java/example/projects/rates/UpstreamTimeoutException.java",
    "examples/spring-boot/src/main/java/example/projects/security/ApiTokenAuthentication.java",
    "examples/spring-boot/src/main/java/example/projects/security/ApiTokenAuthenticationProvider.java",
    "examples/spring-boot/src/main/java/example/projects/security/BearerTokenConverter.java",
    "examples/spring-boot/src/main/java/example/projects/security/SecurityConfig.java",
    "examples/spring-boot/src/main/java/example/projects/store/Identity.java",
    "examples/spring-boot/src/main/java/example/projects/store/Project.java",
    "examples/spring-boot/src/main/java/example/projects/store/ProjectStore.java",
    "examples/spring-boot/src/main/java/example/projects/web/CreateProjectRequest.java",
    "examples/spring-boot/src/main/java/example/projects/web/ProblemErrorController.java",
    "examples/spring-boot/src/main/java/example/projects/web/ProblemHandler.java",
    "examples/spring-boot/src/main/java/example/projects/web/Problems.java",
    "examples/spring-boot/src/main/java/example/projects/web/ProjectsController.java",
    "examples/spring-boot/src/main/java/example/projects/web/RequestBodyLimit.java",
    "examples/spring-boot/src/main/java/example/projects/web/RequestIds.java",
    "examples/spring-boot/src/main/java/example/projects/web/WebConfig.java",
    "examples/spring-boot/src/main/resources/application.properties",
    "examples/spring-boot/src/test/java/example/projects/ContractTest.java",
    "examples/spring-boot/src/test/java/example/projects/FailureTest.java",
    "examples/spring-boot/src/test/java/example/projects/ProcessTest.java",
    "examples/spring-boot/src/test/java/example/projects/ServerLimitsTest.java",
    "examples/spring-boot/src/test/java/example/projects/ShutdownTest.java",
    "examples/spring-boot/src/test/java/example/projects/VirtualThreadsTest.java",
    "examples/spring-boot/src/test/java/example/projects/config/DefaultsTest.java",
    "examples/spring-boot/src/test/java/example/projects/config/ServicePropertiesTest.java",
    "examples/spring-boot/src/test/java/example/projects/rates/RatesClientTest.java",
    "examples/spring-boot/src/test/java/example/projects/security/BearerTokenConverterTest.java",
    "examples/spring-boot/src/test/java/example/projects/store/ProjectStoreTest.java",
    "examples/spring-boot/src/test/java/example/projects/support/Api.java",
    "examples/spring-boot/src/test/java/example/projects/support/TestUpstream.java",
    "examples/spring-boot/src/test/java/example/projects/web/ProblemsTest.java",    "examples/aspnet-core/Directory.Build.props",
    "examples/aspnet-core/Projects.slnx",
    "examples/aspnet-core/README.md",
    "examples/aspnet-core/global.json",
    "examples/aspnet-core/src/Projects/CreateProject.cs",
    "examples/aspnet-core/src/Projects/Problems.cs",
    "examples/aspnet-core/src/Projects/Program.cs",
    "examples/aspnet-core/src/Projects/Projects.csproj",
    "examples/aspnet-core/src/Projects/ProjectsApp.cs",
    "examples/aspnet-core/src/Projects/RatesClient.cs",
    "examples/aspnet-core/src/Projects/ServiceOptions.cs",
    "examples/aspnet-core/src/Projects/Store.cs",
    "examples/aspnet-core/src/Projects/TokenAuthentication.cs",
    "examples/aspnet-core/src/Projects/appsettings.json",
    "examples/aspnet-core/tests/Projects.Tests/ContractTests.cs",
    "examples/aspnet-core/tests/Projects.Tests/DefaultsTests.cs",
    "examples/aspnet-core/tests/Projects.Tests/FailureTests.cs",
    "examples/aspnet-core/tests/Projects.Tests/ProcessTests.cs",
    "examples/aspnet-core/tests/Projects.Tests/Projects.Tests.csproj",
    "examples/aspnet-core/tests/Projects.Tests/RatesClientTests.cs",
    "examples/aspnet-core/tests/Projects.Tests/ServerLimitsTests.cs",
    "examples/aspnet-core/tests/Projects.Tests/ShutdownTests.cs",
    "examples/aspnet-core/tests/Projects.Tests/Support.cs",
    "examples/aspnet-core/tests/Projects.Tests/UnitTests.cs",
    "examples/laravel/README.md",
    "examples/laravel/app/Http/Controllers/ProbeController.php",
    "examples/laravel/app/Http/Controllers/ProjectController.php",
    "examples/laravel/app/Http/Middleware/AccessLog.php",
    "examples/laravel/app/Http/Middleware/AuthenticateToken.php",
    "examples/laravel/app/Http/Middleware/RequestId.php",
    "examples/laravel/app/Http/Middleware/SecurityHeaders.php",
    "examples/laravel/app/Models/ApiToken.php",
    "examples/laravel/app/Models/Project.php",
    "examples/laravel/app/Projects/Amount.php",
    "examples/laravel/app/Projects/CreateProjectInput.php",
    "examples/laravel/app/Projects/Identity.php",
    "examples/laravel/app/Projects/InvalidJson.php",
    "examples/laravel/app/Projects/Problems.php",
    "examples/laravel/app/Projects/ProjectsConfig.php",
    "examples/laravel/app/Projects/StrictJson.php",
    "examples/laravel/app/Projects/StrictQuery.php",
    "examples/laravel/app/Providers/AppServiceProvider.php",
    "examples/laravel/app/Rates/RatesClient.php",
    "examples/laravel/app/Rates/ResponseTooLarge.php",
    "examples/laravel/app/Rates/UpstreamException.php",
    "examples/laravel/app/Rates/UpstreamTimeoutException.php",
    "examples/laravel/artisan",
    "examples/laravel/bootstrap/app.php",
    "examples/laravel/bootstrap/providers.php",
    "examples/laravel/composer.json",
    "examples/laravel/config/filesystems.php",
    "examples/laravel/config/projects.php",
    "examples/laravel/database/migrations/0001_01_01_000000_create_projects_tables.php",
    "examples/laravel/phpunit.xml",
    "examples/laravel/public/index.php",
    "examples/laravel/routes/api.php",
    "examples/laravel/routes/console.php",
    "examples/laravel/tests/Feature/ContractTest.php",
    "examples/laravel/tests/Feature/DefaultsTest.php",
    "examples/laravel/tests/Feature/FailureTest.php",
    "examples/laravel/tests/Feature/ProcessTest.php",
    "examples/laravel/tests/Feature/RatesClientTest.php",
    "examples/laravel/tests/Support/Upstream.php",
    "examples/laravel/tests/Support/upstream-router.php",
    "examples/laravel/tests/TestCase.php",
    "examples/laravel/tests/Unit/AmountTest.php",
    "examples/laravel/tests/Unit/CreateProjectInputTest.php",
    "examples/laravel/tests/Unit/ProblemsTest.php",
    "examples/laravel/tests/Unit/ProjectsConfigTest.php",
    "examples/laravel/tests/Unit/StrictJsonTest.php",
    "examples/laravel/tests/Unit/StrictQueryTest.php",
    "examples/angular/README.md",
    "examples/angular/angular.json",
    "examples/angular/package-lock.json",
    "examples/angular/package.json",
    "examples/angular/playwright.config.ts",
    "examples/angular/server.ts",
    "examples/angular/src/app/api.spec.ts",
    "examples/angular/src/app/api.ts",
    "examples/angular/src/app/app.config.ts",
    "examples/angular/src/app/app.routes.ts",
    "examples/angular/src/app/app.spec.ts",
    "examples/angular/src/app/app.ts",
    "examples/angular/src/app/form-rules.ts",
    "examples/angular/src/app/format.ts",
    "examples/angular/src/app/pages/new-project-page.spec.ts",
    "examples/angular/src/app/pages/new-project-page.ts",
    "examples/angular/src/app/pages/not-found-page.ts",
    "examples/angular/src/app/pages/project-page.spec.ts",
    "examples/angular/src/app/pages/project-page.ts",
    "examples/angular/src/app/pages/projects-page.spec.ts",
    "examples/angular/src/app/pages/projects-page.ts",
    "examples/angular/src/app/testing.ts",
    "examples/angular/src/app/validation.ts",
    "examples/angular/src/index.html",
    "examples/angular/src/main.ts",
    "examples/angular/src/styles.css",
    "examples/angular/tests/e2e/app.spec.ts",
    "examples/angular/tests/node/build.test.ts",
    "examples/angular/tests/node/server.test.ts",
    "examples/angular/tests/node/validation.test.ts",
    "examples/angular/tsconfig.app.json",
    "examples/angular/tsconfig.json",
    "examples/angular/tsconfig.node.json",
    "examples/angular/tsconfig.spec.json",
    "examples/frontend-state/README.md",
    "examples/frontend-state/package-lock.json",
    "examples/frontend-state/package.json",
    "examples/frontend-state/src/api.ts",
    "examples/frontend-state/src/context.tsx",
    "examples/frontend-state/src/preferences.ts",
    "examples/frontend-state/src/projects.tsx",
    "examples/frontend-state/src/query-client.ts",
    "examples/frontend-state/src/session.ts",
    "examples/frontend-state/src/tasks.tsx",
    "examples/frontend-state/src/url-state.ts",
    "examples/frontend-state/tests/preferences.test.ts",
    "examples/frontend-state/tests/projects.test.tsx",
    "examples/frontend-state/tests/query-client.test.ts",
    "examples/frontend-state/tests/session.test.tsx",
    "examples/frontend-state/tests/support.tsx",
    "examples/frontend-state/tests/tasks.test.tsx",
    "examples/frontend-state/tests/url-state.test.ts",
    "examples/frontend-state/tsconfig.json",
    "examples/frontend-state/vitest.config.ts",
    "examples/frontend-performance/README.md",
    "examples/frontend-performance/budgets.json",
    "examples/frontend-performance/package-lock.json",
    "examples/frontend-performance/package.json",
    "examples/frontend-performance/pages/blocking.html",
    "examples/frontend-performance/pages/good.html",
    "examples/frontend-performance/pages/lazy-hero.html",
    "examples/frontend-performance/pages/unsized.html",
    "examples/frontend-performance/pages/yielding.html",
    "examples/frontend-performance/playwright.config.mjs",
    "examples/frontend-performance/scripts/check-budgets.mjs",
    "examples/frontend-performance/server.mjs",
    "examples/frontend-performance/static/app.js",
    "examples/frontend-performance/static/blocking.js",
    "examples/frontend-performance/static/hero-1200.avif",
    "examples/frontend-performance/static/hero-1200.webp",
    "examples/frontend-performance/static/hero-600.avif",
    "examples/frontend-performance/static/hero-600.webp",
    "examples/frontend-performance/static/hero.png",
    "examples/frontend-performance/static/styles.css",
    "examples/frontend-performance/tests/budgets.test.mjs",
    "examples/frontend-performance/tests/lighthouse-support.mjs",
    "examples/frontend-performance/tests/lighthouse.test.mjs",
    "examples/frontend-performance/tests/vitals.spec.mjs",
    "examples/frontend-components/README.md",
    "examples/frontend-components/eslint.config.js",
    "examples/frontend-components/index.html",
    "examples/frontend-components/package-lock.json",
    "examples/frontend-components/package.json",
    "examples/frontend-components/playwright.config.mjs",
    "examples/frontend-components/scripts/build-tokens.mjs",
    "examples/frontend-components/scripts/check-css.mjs",
    "examples/frontend-components/src/features/billing/BillingSummary.tsx",
    "examples/frontend-components/src/features/billing/index.ts",
    "examples/frontend-components/src/features/projects/ProjectCard.tsx",
    "examples/frontend-components/src/features/projects/ProjectList.tsx",
    "examples/frontend-components/src/features/projects/index.ts",
    "examples/frontend-components/src/features/projects/types.ts",
    "examples/frontend-components/src/gallery.tsx",
    "examples/frontend-components/src/ui/Button.tsx",
    "examples/frontend-components/src/ui/Dialog.tsx",
    "examples/frontend-components/src/ui/ExternalLink.tsx",
    "examples/frontend-components/src/ui/Tabs.tsx",
    "examples/frontend-components/src/ui/TextField.tsx",
    "examples/frontend-components/src/ui/components.css",
    "examples/frontend-components/src/ui/index.ts",
    "examples/frontend-components/src/ui/tokens.css",
    "examples/frontend-components/tests/boundaries.test.ts",
    "examples/frontend-components/tests/components.test.tsx",
    "examples/frontend-components/tests/css.test.ts",
    "examples/frontend-components/tests/e2e/gallery.spec.mjs",
    "examples/frontend-components/tests/tokens.test.ts",
    "examples/frontend-components/tokens/base.tokens.json",
    "examples/frontend-components/tokens/contrast-pairs.json",
    "examples/frontend-components/tokens/contrast.tokens.json",
    "examples/frontend-components/tokens/dark.tokens.json",
    "examples/frontend-components/tokens/light.tokens.json",
    "examples/frontend-components/tsconfig.json",
    "examples/frontend-components/vite.config.ts",
    "examples/frontend-components/vitest.config.ts",
    "examples/git-workflow/README.md",
    "examples/git-workflow/changelab/__init__.py",
    "examples/git-workflow/changelab/commits.py",
    "examples/git-workflow/changelab/secrets.py",
    "examples/git-workflow/changelab/semver.py",
    "examples/git-workflow/hooks/pre_receive.py",
    "examples/git-workflow/pyproject.toml",
    "examples/git-workflow/requirements.in",
    "examples/git-workflow/requirements.lock",
    "examples/git-workflow/tests/__init__.py",
    "examples/git-workflow/tests/conftest.py",
    "examples/git-workflow/tests/test_commits.py",
    "examples/git-workflow/tests/test_history.py",
    "examples/git-workflow/tests/test_semver.py",
    "examples/nextjs/README.md",
    "examples/nextjs/app/api/health/route.ts",
    "examples/nextjs/app/api/projects/route.ts",
    "examples/nextjs/app/error.tsx",
    "examples/nextjs/app/globals.css",
    "examples/nextjs/app/layout.tsx",
    "examples/nextjs/app/not-found.tsx",
    "examples/nextjs/app/page.tsx",
    "examples/nextjs/app/projects/ProjectForm.tsx",
    "examples/nextjs/app/projects/[id]/page.tsx",
    "examples/nextjs/app/projects/actions.ts",
    "examples/nextjs/app/projects/page.tsx",
    "examples/nextjs/app/signin/SignInForm.tsx",
    "examples/nextjs/app/signin/actions.ts",
    "examples/nextjs/app/signin/page.tsx",
    "examples/nextjs/instrumentation.ts",
    "examples/nextjs/lib/config.ts",
    "examples/nextjs/lib/form-state.ts",
    "examples/nextjs/lib/format.ts",
    "examples/nextjs/lib/http.ts",
    "examples/nextjs/lib/passwords.ts",
    "examples/nextjs/lib/rate-limit.ts",
    "examples/nextjs/lib/safe-redirect.ts",
    "examples/nextjs/lib/server/auth.ts",
    "examples/nextjs/lib/server/projects.ts",
    "examples/nextjs/lib/server/state.ts",
    "examples/nextjs/lib/session-store.ts",
    "examples/nextjs/lib/validation.ts",
    "examples/nextjs/next.config.ts",
    "examples/nextjs/package-lock.json",
    "examples/nextjs/package.json",
    "examples/nextjs/playwright.config.ts",
    "examples/nextjs/proxy.ts",
    "examples/nextjs/tests/e2e/accessibility.spec.ts",
    "examples/nextjs/tests/e2e/api.spec.ts",
    "examples/nextjs/tests/e2e/auth.spec.ts",
    "examples/nextjs/tests/e2e/projects.spec.ts",
    "examples/nextjs/tests/e2e/security.spec.ts",
    "examples/nextjs/tests/e2e/startup.spec.ts",
    "examples/nextjs/tests/e2e/support.ts",
    "examples/nextjs/tests/react/forms.test.tsx",
    "examples/nextjs/tests/react/setup.ts",
    "examples/nextjs/tests/unit/safe-redirect.test.ts",
    "examples/nextjs/tests/unit/server-parts.test.ts",
    "examples/nextjs/tests/unit/validation.test.ts",
    "examples/nextjs/tsconfig.json",
    "examples/nextjs/vitest.config.mts",
    "examples/sveltekit/README.md",
    "examples/sveltekit/package-lock.json",
    "examples/sveltekit/package.json",
    "examples/sveltekit/playwright.config.ts",
    "examples/sveltekit/src/app.css",
    "examples/sveltekit/src/app.d.ts",
    "examples/sveltekit/src/app.html",
    "examples/sveltekit/src/hooks.server.ts",
    "examples/sveltekit/src/lib/config.ts",
    "examples/sveltekit/src/lib/format.ts",
    "examples/sveltekit/src/lib/http.ts",
    "examples/sveltekit/src/lib/passwords.ts",
    "examples/sveltekit/src/lib/rate-limit.ts",
    "examples/sveltekit/src/lib/safe-redirect.ts",
    "examples/sveltekit/src/lib/server/auth.ts",
    "examples/sveltekit/src/lib/server/guard.ts",
    "examples/sveltekit/src/lib/server/projects.ts",
    "examples/sveltekit/src/lib/server/state.ts",
    "examples/sveltekit/src/lib/session-store.ts",
    "examples/sveltekit/src/lib/validation.ts",
    "examples/sveltekit/src/routes/+error.svelte",
    "examples/sveltekit/src/routes/+layout.server.ts",
    "examples/sveltekit/src/routes/+layout.svelte",
    "examples/sveltekit/src/routes/+page.svelte",
    "examples/sveltekit/src/routes/api/health/+server.ts",
    "examples/sveltekit/src/routes/api/projects/+server.ts",
    "examples/sveltekit/src/routes/projects/+page.server.ts",
    "examples/sveltekit/src/routes/projects/+page.svelte",
    "examples/sveltekit/src/routes/projects/[id]/+page.server.ts",
    "examples/sveltekit/src/routes/projects/[id]/+page.svelte",
    "examples/sveltekit/src/routes/signin/+page.server.ts",
    "examples/sveltekit/src/routes/signin/+page.svelte",
    "examples/sveltekit/src/routes/signout/+page.server.ts",
    "examples/sveltekit/tests/e2e/accessibility.spec.ts",
    "examples/sveltekit/tests/e2e/api.spec.ts",
    "examples/sveltekit/tests/e2e/auth.spec.ts",
    "examples/sveltekit/tests/e2e/projects.spec.ts",
    "examples/sveltekit/tests/e2e/security.spec.ts",
    "examples/sveltekit/tests/e2e/startup.spec.ts",
    "examples/sveltekit/tests/e2e/support.ts",
    "examples/sveltekit/tests/unit/safe-redirect.test.ts",
    "examples/sveltekit/tests/unit/server-parts.test.ts",
    "examples/sveltekit/tests/unit/validation.test.ts",
    "examples/sveltekit/tsconfig.json",
    "examples/sveltekit/vite.config.ts",
    "examples/vue/README.md",
    "examples/vue/index.html",
    "examples/vue/package-lock.json",
    "examples/vue/package.json",
    "examples/vue/playwright.config.ts",
    "examples/vue/src/App.vue",
    "examples/vue/src/api.ts",
    "examples/vue/src/app.css",
    "examples/vue/src/components/ProjectForm.vue",
    "examples/vue/src/components/SafeHtml.vue",
    "examples/vue/src/composables/useAsync.ts",
    "examples/vue/src/format.ts",
    "examples/vue/src/injection.ts",
    "examples/vue/src/main.ts",
    "examples/vue/src/pages/NewProjectPage.vue",
    "examples/vue/src/pages/NotFoundPage.vue",
    "examples/vue/src/pages/ProjectPage.vue",
    "examples/vue/src/pages/ProjectsPage.vue",
    "examples/vue/src/router.ts",
    "examples/vue/src/sanitize.ts",
    "examples/vue/src/validation.ts",
    "examples/vue/tests/e2e/app.spec.ts",
    "examples/vue/tests/node/build.test.ts",
    "examples/vue/tests/node/validation.test.ts",
    "examples/vue/tests/unit/App.test.ts",
    "examples/vue/tests/unit/ProjectForm.test.ts",
    "examples/vue/tests/unit/api.test.ts",
    "examples/vue/tests/unit/sanitize.test.ts",
    "examples/vue/tests/unit/useAsync.test.ts",
    "examples/vue/tsconfig.json",
    "examples/vue/vite.config.ts",
    "examples/languages/dart/pubspec.yaml",
    "examples/languages/dart/pubspec.lock",
    "examples/languages/dart/analysis_options.yaml",
    "examples/languages/dart/lib/parse.dart",
    "examples/languages/dart/lib/read_limited.dart",
    "examples/languages/dart/test/parse_test.dart",
    "examples/languages/dart/test/read_limited_test.dart",
    "examples/flutter/README.md",
    "examples/flutter/pubspec.yaml",
    "examples/flutter/pubspec.lock",
    "examples/flutter/analysis_options.yaml",
    "examples/flutter/lib/main.dart",
    "examples/flutter/lib/src/api.dart",
    "examples/flutter/lib/src/app.dart",
    "examples/flutter/lib/src/deep_links.dart",
    "examples/flutter/lib/src/new_project_page.dart",
    "examples/flutter/lib/src/projects_page.dart",
    "examples/flutter/lib/src/validation.dart",
    "examples/flutter/test/api_test.dart",
    "examples/flutter/test/deep_links_test.dart",
    "examples/flutter/test/fakes.dart",
    "examples/flutter/test/new_project_page_test.dart",
    "examples/flutter/test/projects_page_test.dart",
    "examples/flutter/test/validation_test.dart",
    "examples/react-native/README.md",
    "examples/react-native/package.json",
    "examples/react-native/package-lock.json",
    "examples/react-native/babel.config.js",
    "examples/react-native/jest.config.js",
    "examples/react-native/tsconfig.json",
    "examples/react-native/src/api.ts",
    "examples/react-native/src/ApiContext.tsx",
    "examples/react-native/src/Button.tsx",
    "examples/react-native/src/deepLinks.ts",
    "examples/react-native/src/styles.ts",
    "examples/react-native/src/useAsync.ts",
    "examples/react-native/src/validation.ts",
    "examples/react-native/src/screens/NewProjectScreen.tsx",
    "examples/react-native/src/screens/ProjectsScreen.tsx",
    "examples/react-native/tests/api.test.ts",
    "examples/react-native/tests/deepLinks.test.ts",
    "examples/react-native/tests/NewProjectScreen.test.tsx",
    "examples/react-native/tests/ProjectsScreen.test.tsx",
    "examples/react-native/tests/setup.ts",
    "examples/react-native/tests/sourceRules.test.ts",
    "examples/react-native/tests/useAsync.test.tsx",
    "examples/react-native/tests/validation.test.ts",
    "examples/react-native/tests/fakes.tsx",
]
REQUIRED_TECH = [
    "languages/typescript.md", "languages/javascript.md", "languages/python.md",
    "languages/go.md", "languages/java.md", "languages/csharp.md",
    "languages/php.md", "languages/rust.md", "languages/sql.md", "languages/bash.md",
    "languages/dart.md",
    "frontend/react.md", "frontend/nextjs.md", "frontend/vue.md",
    "frontend/angular.md", "frontend/svelte.md", "frontend/vite.md",
    "mobile/react-native.md", "mobile/flutter.md",
    "backend/nodejs.md", "backend/nestjs.md", "backend/express.md",
    "backend/fastapi.md", "backend/django.md", "backend/laravel.md",
    "backend/spring-boot.md", "backend/aspnet-core.md", "backend/go-services.md",
    "databases/postgresql.md", "databases/mysql.md", "databases/sqlite.md",
    "databases/mongodb.md", "databases/redis.md",
    "infrastructure/docker.md", "infrastructure/kubernetes.md",
    "infrastructure/terraform.md", "infrastructure/github-actions.md",
    "infrastructure/linux.md", "infrastructure/nginx.md",
    "infrastructure/cloud-platforms.md",
]
META_KEYS = ("id", "status", "owner", "last_reviewed", "next_review")
VALID_STATUS = {"current", "draft", "deprecated", "retired"}
LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)]+)\)")
URL_RE = re.compile(r"https?://[^\s)>]+")
HEADING_RE = re.compile(r"^#{1,6}\s+(.+?)\s*#*\s*$")
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
TERMINOLOGY_VARIANTS = {
    r"\bJavascript\b": "JavaScript",
    r"\bTypescript\b": "TypeScript",
    r"\bPostgresql\b": "PostgreSQL",
    r"\bMysql\b": "MySQL",
    r"\bMongodb\b": "MongoDB",
    r"\bGithub\b": "GitHub",
    r"\bNodeJS\b": "Node.js",
    r"\bNextJS\b": "Next.js",
    r"\bNest JS\b": "NestJS",
    r"\bmicro[- ]services?\b": "microservices",
}
TEMPLATE_SECTIONS = {
    "template.adr": (
        "Context", "Problem", "Constraints and decision drivers",
        "Alternatives considered", "Decision", "Advantages", "Disadvantages",
        "Security implications", "Operational implications",
        "Performance implications", "Cost implications", "Consequences", "Status",
    ),
    "template.technical-specification": ("Objective", "Proposed design", "Testing and verification"),
    "template.pull-request": ("Summary", "Verification evidence"),
    "template.incident-postmortem": ("Summary and severity", "Follow-up actions"),
    "template.threat-model": ("System scope and owner", "Threats and abuse cases", "Mitigations and verification"),
    "template.test-plan": ("Objective and scope", "Test cases"),
}
TECH_REQUIRED_HEADING_GROUPS = {
    "version context": ("version context",),
    "architecture": ("architecture",),
    "conventions": ("convention",),
    "dependencies": ("dependenc",),
    "security": ("security",),
    "testing": ("test",),
    "performance": ("performance",),
    "deployment": ("deploy",),
    "anti-patterns": ("anti-pattern", "antipattern"),
    "production readiness": ("production readiness",),
    "references": ("references",),
    "last reviewed": ("last reviewed",),
}
DOMAIN_DIRECTORIES = DOC_DIRS[1:14]


def without_fenced_code(text: str) -> str:
    """Blank the lines of fenced code blocks, keeping line numbers.

    A shell comment such as "# Objective" or a Markdown sample inside a fence is not a heading,
    and a link inside a fence is not rendered, so neither may satisfy or fail a check.
    An unclosed fence runs to the end of the document, as in CommonMark.
    """
    lines = []
    fence = None
    for line in text.split("\n"):
        match = FENCE_RE.match(line)
        if fence is None:
            if match:
                fence = match.group(1)
                lines.append("")
            else:
                lines.append(line)
            continue
        lines.append("")
        if match and match.group(1)[0] == fence[0] and len(match.group(1)) >= len(fence) and line.strip() == match.group(1):
            fence = None
    return "\n".join(lines)


def headings_in(body: str) -> set[str]:
    return {
        match.group(1).strip().lower()
        for match in map(HEADING_RE.match, without_fenced_code(body).splitlines()) if match
    }


def metadata_for(path: Path):
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---\n", 4)
    if end < 0:
        return {}, text
    values = {}
    for line in text[4:end].splitlines():
        if not line.strip() or line.lstrip().startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        values[key.strip()] = value.strip().strip("'\"")
    return values, text[end + 5:]


def anchors_for(path: Path) -> set[str]:
    text = without_fenced_code(path.read_text(encoding="utf-8"))
    counts = defaultdict(int)
    anchors = set()
    for line in text.splitlines():
        match = HEADING_RE.match(line)
        if not match:
            continue
        title = re.sub(r"\x60([^\x60]*)\x60", r"\1", match.group(1))
        title = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", title)
        slug = title.lower().strip()
        slug = re.sub(r"[^\w -]", "", slug, flags=re.UNICODE)
        slug = re.sub(r"\s", "-", slug)
        occurrence = counts[slug]
        counts[slug] += 1
        anchors.add(slug if occurrence == 0 else f"{slug}-{occurrence}")
    return anchors


def check_structure() -> list[str]:
    errors = []
    for name in REQUIRED_ROOT_FILES:
        if not (ROOT / name).is_file():
            errors.append(f"missing required root file: {name}")
    if not (ROOT / ".github" / "copilot-instructions.md").is_file():
        errors.append("missing GitHub Copilot adapter: .github/copilot-instructions.md")
    for name in DOC_DIRS:
        if not (ROOT / name).is_dir():
            errors.append(f"missing required directory: {name}")
    for name in REQUIRED_DOCS:
        if not (ROOT / name).is_file():
            errors.append(f"missing required standard: {name}")
    for relative in REQUIRED_EXAMPLE_FILES:
        if not (ROOT / relative).is_file():
            errors.append(f"missing required reference example asset: {relative}")
    tech_root = ROOT / "14-technology-standards"
    for name in ("languages", "frontend", "mobile", "backend", "databases", "infrastructure"):
        if not (tech_root / name).is_dir():
            errors.append(f"missing technology category: 14-technology-standards/{name}")
    for relative in REQUIRED_TECH:
        if not (tech_root / relative).is_file():
            errors.append(f"missing requested technology page: 14-technology-standards/{relative}")
    for script in ("validate_repository.py", "check_links.py", "validate_structure.py", "doc_report.py"):
        if not (ROOT / "scripts" / script).is_file():
            errors.append(f"missing validation script: scripts/{script}")
    return errors


def standard_markdown_files() -> list[Path]:
    result = []
    for directory in DOC_DIRS:
        base = ROOT / directory
        if base.is_dir():
            result.extend(sorted(base.rglob("*.md")))
    return result


def check_metadata(paths: list[Path]) -> list[str]:
    errors = []
    seen = {}
    today = dt.date.today()
    for path in paths:
        relative = path.relative_to(ROOT).as_posix()
        meta, body = metadata_for(path)
        if not meta:
            errors.append(f"{relative}: missing YAML front matter")
            continue
        for key in META_KEYS:
            if not meta.get(key):
                errors.append(f"{relative}: missing metadata field '{key}'")
        doc_id = meta.get("id", "")
        if doc_id:
            if not re.fullmatch(r"[a-z0-9]+(?:[.-][a-z0-9]+)*", doc_id):
                errors.append(f"{relative}: invalid document id '{doc_id}'")
            elif doc_id in seen:
                other = seen[doc_id].relative_to(ROOT).as_posix()
                errors.append(f"{relative}: duplicate id '{doc_id}' also used by {other}")
            else:
                seen[doc_id] = path
        if meta.get("status") and meta["status"] not in VALID_STATUS:
            errors.append(f"{relative}: status must be one of {', '.join(sorted(VALID_STATUS))}")
        if not re.search(r"^#\s+\S", without_fenced_code(body), flags=re.MULTILINE):
            errors.append(f"{relative}: missing level-one title")
        dates = {}
        for key in ("last_reviewed", "next_review"):
            try:
                dates[key] = dt.date.fromisoformat(meta.get(key, ""))
            except ValueError:
                errors.append(f"{relative}: {key} must be an ISO date (YYYY-MM-DD)")
        if "last_reviewed" in dates and "next_review" in dates:
            if dates["next_review"] < dates["last_reviewed"]:
                errors.append(f"{relative}: next_review precedes last_reviewed")
            if dates["last_reviewed"] > today:
                errors.append(f"{relative}: last_reviewed is in the future")
        if meta.get("owner", "").lower() in {"tbd", "todo", "unknown"}:
            errors.append(f"{relative}: owner must be an accountable role, not a placeholder")
        if meta.get("id") in TEMPLATE_SECTIONS:
            headings = headings_in(body)
            for section in TEMPLATE_SECTIONS[meta["id"]]:
                if section.lower() not in headings:
                    errors.append(f"{relative}: required template section missing: {section}")
    return errors


def check_required_sections() -> list[str]:
    errors = []
    for directory in DOMAIN_DIRECTORIES:
        for path in sorted((ROOT / directory).rglob("*.md")):
            _, body = metadata_for(path)
            headings = headings_in(body)
            for section in ("objective", "references", "last reviewed"):
                if section not in headings:
                    errors.append(f"{path.relative_to(ROOT).as_posix()}: required section missing: {section}")

    tech_root = ROOT / "14-technology-standards"
    for relative in REQUIRED_TECH:
        path = tech_root / relative
        if not path.is_file():
            continue
        _, body = metadata_for(path)
        headings = headings_in(body)
        for label, alternatives in TECH_REQUIRED_HEADING_GROUPS.items():
            if not any(any(term in heading for term in alternatives) for heading in headings):
                errors.append(f"{path.relative_to(ROOT).as_posix()}: technology section missing: {label}")
    return errors


def check_links(paths: list[Path]) -> list[str]:
    errors = []
    anchor_cache = {}
    for source in paths:
        text = without_fenced_code(source.read_text(encoding="utf-8"))
        for match in LINK_RE.finditer(text):
            target = match.group(1).strip().split(maxsplit=1)[0].strip("<>")
            if not target or target.startswith("#"):
                target_path = source
                fragment = target[1:] if target.startswith("#") else ""
            else:
                if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target) or target.startswith("//"):
                    continue
                target_path_text, _, fragment = target.partition("#")
                target_path = (source.parent / target_path_text).resolve() if target_path_text else source
            if target_path.is_dir():
                candidates = [target_path / "README.md", target_path / "index.md", target_path / "INDEX.md"]
                resolved = next((item for item in candidates if item.is_file()), None)
                if resolved is None:
                    errors.append(f"{source.relative_to(ROOT).as_posix()}: link target directory has no index: {target}")
                    continue
                target_path = resolved
            if not target_path.is_file():
                errors.append(f"{source.relative_to(ROOT).as_posix()}: broken internal link: {target}")
                continue
            if fragment:
                target_path = target_path.resolve()
                if target_path not in anchor_cache:
                    anchor_cache[target_path] = anchors_for(target_path)
                if fragment.lower() not in anchor_cache[target_path]:
                    errors.append(f"{source.relative_to(ROOT).as_posix()}: missing anchor '{fragment}' in {target_path.relative_to(ROOT).as_posix()}")
    return errors


def check_references_and_terminology(paths: list[Path]) -> list[str]:
    errors = []
    compiled_terms = [(re.compile(pattern), canonical) for pattern, canonical in TERMINOLOGY_VARIANTS.items()]
    for source in paths:
        text = source.read_text(encoding="utf-8")
        relative = source.relative_to(ROOT).as_posix()
        for url in URL_RE.findall(text):
            try:
                parsed = urlsplit(url)
                valid = parsed.scheme in {"http", "https"} and bool(parsed.netloc) and " " not in parsed.netloc
            except ValueError:
                valid = False
            if not valid:
                errors.append(f"{relative}: malformed external reference: {url}")
        for pattern, canonical in compiled_terms:
            if pattern.search(text):
                errors.append(f"{relative}: use canonical technology term '{canonical}'")
    return errors


def report(title: str, errors: list[str]) -> int:
    print(title)
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        print(f"Result: FAIL ({len(errors)} issue(s))")
        return 1
    print("Result: PASS")
    return 0


def main() -> int:
    paths = standard_markdown_files()
    errors = check_structure()
    errors.extend(check_metadata(paths))
    errors.extend(check_required_sections())
    roots = [ROOT / name for name in (
        "README.md", "AGENTS.md", "CLAUDE.md", "CODEX.md", "CONTRIBUTING.md", "INDEX.md",
        "PROGRESS.md", "QUALITY_ASSESSMENT.md", "REVIEW_TRACKER.md", "CHANGELOG.md",
        ".github/copilot-instructions.md", "starter-kit/README.md"
    )]
    errors.extend(check_links(paths + roots))
    errors.extend(check_references_and_terminology(paths + roots))
    result = report("Engineering Standards repository validation", errors)
    print(f"Standards pages checked: {len(paths)}")
    print("Remote URL availability and technical correctness are not checked.")
    return result


if __name__ == "__main__":
    sys.exit(main())
