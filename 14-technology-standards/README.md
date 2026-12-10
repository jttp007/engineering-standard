---
id: technology.catalog
status: current
owner: Technology Standards Maintainer
last_reviewed: 2026-12-09
next_review: 2027-06-09
---
# Technology standards catalog

These pages define focused defaults for the named ecosystems. They supplement, and do not repeat, the domain standards in INDEX.md. For each adoption, pin the project's actual runtime, framework, engine, provider, and tool versions; verify support and upgrade policy from the official references linked by the page.

Individual technology pages are drafts pending competent review. A checked release date or official link is evidence for that specific version statement, not approval of the whole guide.

## How to read the tables

- **Status** and **Last reviewed** come from each guide's front matter. `draft` means pending review; no guide is `current` yet.
- **Review state** is the guide's row in [REVIEW_TRACKER.md](../REVIEW_TRACKER.md). `READY_FOR_VALIDATION` means the editorial pass found no blocking gap and a competent reviewer still has to validate it.
- **Tested examples** are the example folders the guide links to; each runs in CI. A guide's claims are only as tested as what those examples exercise, which each example's README lists under its limits.

`python scripts/doc_report.py` fails when a table row disagrees with the guide's front matter or the tracker, when a guide's tested examples differ from the links in the guide, or when a guide is missing from the tables, so the tables cannot drift silently.

## Choosing a technology

Start from the problem and the domain standards, not from a guide. Record the choice, the alternatives and the version policy in an [architecture decision record](../17-templates/architecture-decision-record.md). Before adopting a version, read its guide's version and support section and the official lifecycle source it links, and prefer a version with security support for the life of the project's next release.

## Languages

| Guide | Status | Last reviewed | Review state | Tested examples |
| --- | --- | --- | --- | --- |
| [TypeScript](languages/typescript.md) | draft | 2026-12-07 | `READY_FOR_VALIDATION` | [languages](../examples/languages/README.md) |
| [JavaScript](languages/javascript.md) | draft | 2026-12-07 | `READY_FOR_VALIDATION` | [languages](../examples/languages/README.md) |
| [Python](languages/python.md) | draft | 2026-12-07 | `READY_FOR_VALIDATION` | [languages](../examples/languages/README.md), [secure-fastapi](../examples/secure-fastapi/README.md) |
| [Go](languages/go.md) | draft | 2026-12-07 | `READY_FOR_VALIDATION` | [languages](../examples/languages/README.md) |
| [Java](languages/java.md) | draft | 2026-12-07 | `READY_FOR_VALIDATION` | [languages](../examples/languages/README.md) |
| [C#](languages/csharp.md) | draft | 2026-12-07 | `READY_FOR_VALIDATION` | [languages](../examples/languages/README.md) |
| [PHP](languages/php.md) | draft | 2026-12-07 | `READY_FOR_VALIDATION` | [languages](../examples/languages/README.md) |
| [Rust](languages/rust.md) | draft | 2026-12-07 | `READY_FOR_VALIDATION` | [languages](../examples/languages/README.md) |
| [SQL](languages/sql.md) | draft | 2026-12-07 | `READY_FOR_VALIDATION` | [database-engines](../examples/database-engines/README.md), [languages](../examples/languages/README.md), [secure-fastapi](../examples/secure-fastapi/README.md) |
| [Bash](languages/bash.md) | draft | 2026-12-07 | `READY_FOR_VALIDATION` | [languages](../examples/languages/README.md) |
| [Dart](languages/dart.md) | draft | 2026-12-09 | `READY_FOR_VALIDATION` | [languages](../examples/languages/README.md) |

## Frontend

| Guide | Status | Last reviewed | Review state | Tested examples |
| --- | --- | --- | --- | --- |
| [React](frontend/react.md) | draft | 2026-12-08 | `READY_FOR_VALIDATION` | [frontend-a11y](../examples/frontend-a11y/README.md), [nextjs](../examples/nextjs/README.md) |
| [Next.js](frontend/nextjs.md) | draft | 2026-12-08 | `READY_FOR_VALIDATION` | [nextjs](../examples/nextjs/README.md) |
| [Vue](frontend/vue.md) | draft | 2026-12-08 | `READY_FOR_VALIDATION` | [vue](../examples/vue/README.md) |
| [Angular](frontend/angular.md) | draft | 2026-12-08 | `READY_FOR_VALIDATION` | [angular](../examples/angular/README.md) |
| [Svelte](frontend/svelte.md) | draft | 2026-12-08 | `READY_FOR_VALIDATION` | [sveltekit](../examples/sveltekit/README.md) |
| [Vite](frontend/vite.md) | draft | 2026-12-07 | `READY_FOR_VALIDATION` | [frontend-a11y](../examples/frontend-a11y/README.md), [frontend-vite](../examples/frontend-vite/README.md) |

## Mobile

Mobile guides build on the frontend standards and the guides for their language: React Native on [React](frontend/react.md) and [TypeScript](languages/typescript.md), Flutter on [Dart](languages/dart.md). Both depend on store rules (App Store SDK and Google Play target API levels) that change every year; check them before each release.

| Guide | Status | Last reviewed | Review state | Tested examples |
| --- | --- | --- | --- | --- |
| [React Native](mobile/react-native.md) | draft | 2026-12-09 | `READY_FOR_VALIDATION` | [react-native](../examples/react-native/README.md) |
| [Flutter](mobile/flutter.md) | draft | 2026-12-09 | `READY_FOR_VALIDATION` | [flutter](../examples/flutter/README.md) |

## Backend

Backend guides add ecosystem-specific advice to the shared [backend baseline](../04-backend/backend-baseline.md), [API design](../04-backend/api-design.md), [data integration](../04-backend/data-integration.md), [background processing](../04-backend/background-processing.md), and [observability](../04-backend/observability.md). Review the named official lifecycle/support sources before selecting a version.

| Guide | Status | Last reviewed | Review state | Tested examples |
| --- | --- | --- | --- | --- |
| [Node.js](backend/nodejs.md) | draft | 2026-12-07 | `READY_FOR_VALIDATION` | [node-web](../examples/node-web/README.md) |
| [NestJS](backend/nestjs.md) | draft | 2026-12-07 | `READY_FOR_VALIDATION` | [node-web](../examples/node-web/README.md) |
| [Express](backend/express.md) | draft | 2026-12-07 | `READY_FOR_VALIDATION` | [node-web](../examples/node-web/README.md) |
| [FastAPI](backend/fastapi.md) | draft | 2026-12-07 | `READY_FOR_VALIDATION` | [python-web](../examples/python-web/README.md), [secure-fastapi](../examples/secure-fastapi/README.md) |
| [Django](backend/django.md) | draft | 2026-12-07 | `READY_FOR_VALIDATION` | [python-web](../examples/python-web/README.md) |
| [Laravel](backend/laravel.md) | draft | 2026-12-08 | `READY_FOR_VALIDATION` | [laravel](../examples/laravel/README.md) |
| [Spring Boot](backend/spring-boot.md) | draft | 2026-12-08 | `READY_FOR_VALIDATION` | [spring-boot](../examples/spring-boot/README.md) |
| [ASP.NET Core](backend/aspnet-core.md) | draft | 2026-12-08 | `READY_FOR_VALIDATION` | [aspnet-core](../examples/aspnet-core/README.md) |
| [Go services](backend/go-services.md) | draft | 2026-12-08 | `READY_FOR_VALIDATION` | [go-service](../examples/go-service/README.md) |

## Databases and infrastructure

| Guide | Status | Last reviewed | Review state | Tested examples |
| --- | --- | --- | --- | --- |
| [PostgreSQL](databases/postgresql.md) | draft | 2026-12-07 | `READY_FOR_VALIDATION` | [database-engines](../examples/database-engines/README.md) |
| [MySQL](databases/mysql.md) | draft | 2026-12-07 | `READY_FOR_VALIDATION` | [database-engines](../examples/database-engines/README.md) |
| [SQLite](databases/sqlite.md) | draft | 2026-12-07 | `READY_FOR_VALIDATION` | [database-engines](../examples/database-engines/README.md) |
| [MongoDB](databases/mongodb.md) | draft | 2026-12-07 | `READY_FOR_VALIDATION` | [database-engines](../examples/database-engines/README.md) |
| [Redis](databases/redis.md) | draft | 2026-12-07 | `READY_FOR_VALIDATION` | [database-engines](../examples/database-engines/README.md) |
| [Docker](infrastructure/docker.md) | draft | 2026-12-07 | `READY_FOR_VALIDATION` | [infrastructure](../examples/infrastructure/README.md) |
| [Kubernetes](infrastructure/kubernetes.md) | draft | 2026-12-07 | `READY_FOR_VALIDATION` | [infrastructure](../examples/infrastructure/README.md) |
| [Terraform and OpenTofu](infrastructure/terraform.md) | draft | 2026-12-07 | `READY_FOR_VALIDATION` | [infrastructure](../examples/infrastructure/README.md) |
| [GitHub Actions](infrastructure/github-actions.md) | draft | 2026-12-07 | `READY_FOR_VALIDATION` | [infrastructure](../examples/infrastructure/README.md) |
| [Linux](infrastructure/linux.md) | draft | 2026-12-07 | `READY_FOR_VALIDATION` | [infrastructure](../examples/infrastructure/README.md) |
| [Nginx](infrastructure/nginx.md) | draft | 2026-12-07 | `READY_FOR_VALIDATION` | [infrastructure](../examples/infrastructure/README.md) |
| [AWS, Azure, GCP, and self-hosting](infrastructure/cloud-platforms.md) | draft | 2026-12-07 | `READY_FOR_VALIDATION` | [infrastructure](../examples/infrastructure/README.md) |

## Version and maintenance rule

Review pages on the cadence in their metadata and sooner when upstream changes affect support, security, behavior, or deployment assumptions. The reviewed date is not a guarantee that a project's selected version is current. If a project pins a particular version, apply that version's official documentation and support policy.
