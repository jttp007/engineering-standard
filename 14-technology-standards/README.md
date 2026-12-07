---
id: technology.catalog
status: current
owner: Technology Standards Maintainer
last_reviewed: 2026-12-06
next_review: 2027-06-06
---
# Technology standards catalog

These pages define focused defaults for the named ecosystems. They supplement, and do not repeat, the domain standards in INDEX.md. For each adoption, pin the project's actual runtime, framework, engine, provider, and tool versions; verify support and upgrade policy from the official references linked by the page.

Individual technology pages are drafts pending competent review. A checked release date or official link is evidence for that specific version statement, not approval of the whole guide.

## Languages

- [TypeScript](languages/typescript.md)
- [JavaScript](languages/javascript.md)
- [Python](languages/python.md)
- [Go](languages/go.md)
- [Java](languages/java.md)
- [C#](languages/csharp.md)
- [PHP](languages/php.md)
- [Rust](languages/rust.md)
- [SQL](languages/sql.md)
- [Bash](languages/bash.md)

## Frontend

- [React](frontend/react.md)
- [Next.js](frontend/nextjs.md)
- [Vue](frontend/vue.md)
- [Angular](frontend/angular.md)
- [Svelte](frontend/svelte.md)
- [Vite](frontend/vite.md)

## Backend

Backend guides add ecosystem-specific advice to the shared [backend baseline](../04-backend/backend-baseline.md), [API design](../04-backend/api-design.md), [data integration](../04-backend/data-integration.md), [background processing](../04-backend/background-processing.md), and [observability](../04-backend/observability.md). Review the named official lifecycle/support sources before selecting a version.

- [Node.js](backend/nodejs.md)
- [NestJS](backend/nestjs.md)
- [Express](backend/express.md)
- [FastAPI](backend/fastapi.md)
- [Django](backend/django.md)
- [Laravel](backend/laravel.md)
- [Spring Boot](backend/spring-boot.md)
- [ASP.NET Core](backend/aspnet-core.md)
- [Go services](backend/go-services.md)

## Databases and infrastructure

- [PostgreSQL](databases/postgresql.md)
- [MySQL](databases/mysql.md)
- [SQLite](databases/sqlite.md)
- [MongoDB](databases/mongodb.md)
- [Redis](databases/redis.md)
- [Docker](infrastructure/docker.md)
- [Kubernetes](infrastructure/kubernetes.md)
- [Terraform and OpenTofu](infrastructure/terraform.md)
- [GitHub Actions](infrastructure/github-actions.md)
- [Linux](infrastructure/linux.md)
- [Nginx](infrastructure/nginx.md)
- [AWS, Azure, GCP, and self-hosting](infrastructure/cloud-platforms.md)

## Version and maintenance rule

Review pages on the cadence in their metadata and sooner when upstream changes affect support, security, behavior, or deployment assumptions. The reviewed date is not a guarantee that a project's selected version is current. If a project pins a particular version, apply that version's official documentation and support policy.
