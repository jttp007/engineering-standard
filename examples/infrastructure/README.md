# Infrastructure examples

Executable evidence for the [Docker](../../14-technology-standards/infrastructure/docker.md), [Nginx](../../14-technology-standards/infrastructure/nginx.md), [GitHub Actions](../../14-technology-standards/infrastructure/github-actions.md), and [Linux](../../14-technology-standards/infrastructure/linux.md) guides. One small standard-library HTTP service (`docker/app/server.py`) is packaged as a container image, put behind nginx, and run as a hardened systemd unit, and the tests check each layer's controls by observing behavior rather than reading configuration.

## What each folder shows

| Folder | What it contains | What the tests check |
| --- | --- | --- |
| `docker` | A multi-stage `Dockerfile` with the base image pinned by digest, a fixed non-root UID, root-owned read-only code, an exec-form `ENTRYPOINT`, a `HEALTHCHECK`, and build checks set to fail on any warning; a deny-by-default `.dockerignore`. | Build checks pass. The container runs as UID 10001 with no capabilities on a read-only filesystem, becomes healthy, and stops on `SIGTERM` in under a second with exit code 0. A shell-form `ENTRYPOINT` fails the build check (`JSONArgsRecommended`) and, built anyway, ignores `SIGTERM` until Docker kills it (exit 137). A token passed as a build argument is found in `docker history` and in the saved image; the same token passed as a secret mount is found in neither. |
| `nginx` | A reverse-proxy `nginx.conf` with shared snippets, and a `compose.yaml` that runs nginx 1.30 and the demo service as non-root users with read-only filesystems, no capabilities, and memory and process limits. | `nginx -t`; no version in the `Server` header; `X-Powered-By` stripped; client-supplied `X-Forwarded-For` ignored; HTTP/1.1 upstream; security headers on 200, 404, and 413 responses and in a location that adds its own header; 413 for a 2 MiB body; 400 for a 9 KB header; status page forbidden; HTTP redirects to HTTPS; unknown `Host` gets no response (444); unknown SNI refused in the handshake; TLS 1.3 accepted and TLS 1.1 refused; rate limit returns 429. |
| `github-actions` | `good.yml`, a pull-request workflow written to pass the linters, and `bad.yml`, with planted problems. Neither is in `.github/workflows`, so neither runs. | actionlint and zizmor (offline) report nothing for `good.yml` or for this repository's own [`validate.yml`](../../.github/workflows/validate.yml). For `bad.yml`, actionlint reports script injection, and zizmor reports `template-injection`, `dangerous-triggers`, `unpinned-uses`, `artipacked`, and (pedantic persona) `excessive-permissions`. |
| `linux` | `demo.service`, a hardened systemd unit (dynamic user, read-only system, no capabilities, system-call filter, address and IP restrictions, resource limits), and `demo-baseline.service` without hardening. | `systemd-analyze verify` passes for both. `systemd-analyze security` rates the hardened unit 0.9 (SAFE) and the baseline 9.4 (UNSAFE). On a host with systemd as PID 1 and passwordless `sudo` (the CI runner), the hardened unit starts, serves requests as a non-root user, and stops with result `success`. |

## Run it

Python 3.12 or newer, Docker Engine with BuildKit and the Compose plugin, OpenSSL, and `systemd-analyze`. Ports 18081 and 18443 on 127.0.0.1 must be free.

```bash
cd examples/infrastructure
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.lock
pytest && ruff format --check . && ruff check . && mypy
```

Docker tests skip when no Docker daemon is reachable, and the live systemd test skips unless systemd is PID 1 and `sudo -n` works. CI sets `REQUIRE_DOCKER=1` and `REQUIRE_SYSTEMD=1`, which turn those skips into failures.

## Recorded result

On 2026-12-07 in a Linux container with Docker Engine 29.9.3 (Compose 5.7.1), systemd 255, OpenSSL 3.0.13, and Python 3.13.18: 26 passed and 1 skipped (the live systemd test, which needs systemd as PID 1). Images: `python:3.14-slim-trixie` (Python 3.14.10) and `nginx:1.30.8-alpine`, both pinned by digest. Tools: actionlint 1.7.12, zizmor 1.33.1, ShellCheck 0.11.0, pytest 9.2.0, Ruff 0.17.6, mypy 2.4.1 (strict).

Mutations tried, each of which failed as intended:

- Removing `always` from the security headers (the 404 and 413 checks failed).
- Removing the security-header `include` from the `/static/` location, which has its own `add_header` (two tests failed: nginx drops inherited `add_header` directives when a location defines any).
- `proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for` (the spoofed address reached the app).
- `server_tokens on` (the version check failed).
- Removing `USER 10001:10001` from the Dockerfile (the non-root test failed).
- Unpinning `actions/checkout` in `good.yml` (zizmor reported `unpinned-uses`).
- Removing `SystemCallFilter`, `ProtectSystem`, and `CapabilityBoundingSet` from the unit (exposure rose to 4.3 and the threshold test failed).

One mutation did not fail: removing `proxy_http_version 1.1` and `proxy_set_header Connection ""`. nginx 1.30 already defaults to HTTP/1.1 with keepalive towards upstreams; earlier releases used HTTP/1.0 and closed each upstream connection. The example keeps both lines so the intent survives a downgrade.

## Limits

- One machine and one architecture (linux/amd64). Images were not scanned or signed here; the Docker guide covers both.
- The TLS certificate is self-signed and generated per run. Certificate issuance, renewal, and OCSP are not exercised.
- The rate limit is per client address on one nginx instance; it does not coordinate across replicas.
- The live systemd test runs only on hosts with systemd as PID 1, so the local run covers the static analysis only; CI covers the live run.
