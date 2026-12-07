# Infrastructure examples

Executable evidence for the [Docker](../../14-technology-standards/infrastructure/docker.md), [Nginx](../../14-technology-standards/infrastructure/nginx.md), [GitHub Actions](../../14-technology-standards/infrastructure/github-actions.md), [Linux](../../14-technology-standards/infrastructure/linux.md), [Kubernetes](../../14-technology-standards/infrastructure/kubernetes.md), and [Terraform](../../14-technology-standards/infrastructure/terraform.md) guides, and for the delivery standards on [CI pipelines and supply chain](../../07-devops/ci-and-supply-chain.md) and [release and rollback](../../07-devops/release-and-rollback.md). One small standard-library HTTP service (`docker/app/server.py`) is packaged as a container image, put behind nginx, run as a hardened systemd unit, and deployed to Kubernetes, and the tests check each layer's controls by observing behavior rather than reading configuration. A Terraform module for artifact storage and a GitHub OpenID Connect deploy role is tested against a mocked AWS provider.

## What each folder shows

| Folder | What it contains | What the tests check |
| --- | --- | --- |
| `docker` | A multi-stage `Dockerfile` with the base image pinned by digest, a fixed non-root UID, root-owned read-only code, an exec-form `ENTRYPOINT`, a `HEALTHCHECK`, and build checks set to fail on any warning; a deny-by-default `.dockerignore`. | Build checks pass. The container runs as UID 10001 with no capabilities on a read-only filesystem, becomes healthy, and stops on `SIGTERM` in under a second with exit code 0. A shell-form `ENTRYPOINT` fails the build check (`JSONArgsRecommended`) and, built anyway, ignores `SIGTERM` until Docker kills it (exit 137). A token passed as a build argument is found in `docker history` and in the saved image; the same token passed as a secret mount is found in neither. |
| `docker` (supply chain) | The same `Dockerfile`, built with BuildKit into OCI layouts with `--provenance=mode=max --sbom=true`, and with `SOURCE_DATE_EPOCH` plus `rewrite-timestamp=true`. | Two `--no-cache` builds with a fixed `SOURCE_DATE_EPOCH` have the same digest, and two without it differ. The attestation manifest references the image digest and holds SLSA v1 provenance and an SPDX SBOM. The provenance lists exactly the base image digest pinned in the Dockerfile and the commit from `git rev-parse HEAD`. `mode=max` provenance contains a `--build-arg` value. The SBOM lists `openssl`, and lists `python` at the version the running image reports. |
| `nginx` | A reverse-proxy `nginx.conf` with shared snippets, and a `compose.yaml` that runs nginx 1.30 and the demo service as non-root users with read-only filesystems, no capabilities, and memory and process limits. | `nginx -t`; no version in the `Server` header; `X-Powered-By` stripped; client-supplied `X-Forwarded-For` ignored; HTTP/1.1 upstream; security headers on 200, 404, and 413 responses and in a location that adds its own header; 413 for a 2 MiB body; 400 for a 9 KB header; status page forbidden; HTTP redirects to HTTPS; unknown `Host` gets no response (444); unknown SNI refused in the handshake; TLS 1.3 accepted and TLS 1.1 refused; rate limit returns 429. |
| `github-actions` | `good.yml`, a pull-request workflow written to pass the linters, and `bad.yml`, with planted problems. Neither is in `.github/workflows`, so neither runs. | actionlint and zizmor (offline) report nothing for `good.yml` or for this repository's own [`validate.yml`](../../.github/workflows/validate.yml). For `bad.yml`, actionlint reports script injection, and zizmor reports `template-injection`, `dangerous-triggers`, `unpinned-uses`, `artipacked`, and (pedantic persona) `excessive-permissions`. |
| `linux` | `demo.service`, a hardened systemd unit (dynamic user, read-only system, no capabilities, system-call filter, address and IP restrictions, resource limits), and `demo-baseline.service` without hardening. | `systemd-analyze verify` passes for both. `systemd-analyze security` rates the hardened unit 0.9 (SAFE) and the baseline 9.4 (UNSAFE). On a host with systemd as PID 1 and passwordless `sudo` (the CI runner), the hardened unit starts, serves requests as a non-root user, and stops with result `success`. |
| `kubernetes` | `namespace.yaml` (Pod Security Admission `restricted` pinned to `v1.37` for enforce, warn, and audit), `app.yaml` (a ServiceAccount without a mounted token, a two-replica Deployment that runs as UID 10001 on a read-only root filesystem with all capabilities dropped, `RuntimeDefault` seccomp, resource requests and a memory limit, startup, readiness, and liveness probes, a Service, and a PodDisruptionBudget), and `network-policy.yaml` (default-deny for ingress and egress, then one allow rule each way). | Against any API server: the manifests pass server-side dry-run with no warnings; a privileged pod is rejected with each restricted-profile violation named; a Deployment without a security context is accepted with a warning, but its ReplicaSet creates no pods (Pod Security checks Pods, not their controllers). On a cluster that can run the image (`RUN_K8S_WORKLOADS=1`, kind in CI): both replicas are ready, run as UID 10001, and cannot write to the root filesystem; the disruption budget allows one disruption; a labelled client in the namespace reaches the Service, while an unlabelled client (no egress rule, so not even DNS) and a labelled client in another namespace are both blocked; a release whose pods never become ready stops at one surge pod with both old pods still ready and `ProgressDeadlineExceeded` after 30 seconds, and `kubectl rollout undo` restores the previous template. |
| `terraform` | A module with a KMS key (rotation on), an S3 bucket (public access blocked, ACLs disabled, versioning, SSE-KMS, `force_destroy = false`, a policy that denies plain HTTP), and an IAM role that GitHub Actions can assume through OpenID Connect from exactly one repository and environment. Backups (`backup.tf`): AWS Backup vaults with their own KMS keys and compliance-mode vault locks in two regions, a daily plan that copies every recovery point to the second region, and a monthly restore test of the bucket. Input validation rejects wildcard repositories, missing ownership tags, and backup retention outside the vault lock's bounds; a precondition rejects a recovery region equal to the primary region. A committed `.terraform.lock.hcl` with `zh:` hashes for every platform. | `terraform fmt -check`, `terraform validate`, and 13 `terraform test` runs in two files against `mock_provider "aws"` (no account or credentials): the bucket is private, encrypted, and versioned; the policy denies non-TLS requests; the trust policy uses `StringEquals` on both `sub` and `aud`; the deploy policy has no wildcard actions or resources; a wildcard repository and missing tags are rejected by `expect_failures`; both vault locks are in compliance mode and the vaults cannot be force-destroyed; every backup is copied to the recovery-region vault; retention fits inside the lock bounds; the vaults use their own keys, not the data key; the restore test covers the bucket; too-short retention and a same-region recovery vault are rejected. `init` runs with `-lockfile=readonly`, so an unlocked provider change fails. |

## Run it

Python 3.12 or newer, Docker Engine with BuildKit and the Compose plugin, OpenSSL, and `systemd-analyze`. Ports 18081 and 18443 on 127.0.0.1 must be free. For the Kubernetes tests, `kubectl` and a cluster in `KUBECONFIG` (Kubernetes 1.37 or newer, because the namespace pins the `v1.37` policy). For the Terraform tests, Terraform 1.17 or newer (OpenTofu 1.13 also runs `test` with mocked providers, but CI uses Terraform).

```bash
cd examples/infrastructure
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.lock
pytest && ruff format --check . && ruff check . && mypy

# Optional: run the Kubernetes workload tests on a local kind cluster (what CI does).
kind create cluster --name es-infra --wait 180s
docker build --tag es-infra-demo:test docker
kind load docker-image es-infra-demo:test --name es-infra
RUN_K8S_WORKLOADS=1 pytest tests/test_kubernetes.py
kind delete cluster --name es-infra
```

Docker tests skip when no Docker daemon is reachable, the live systemd test skips unless systemd is PID 1 and `sudo -n` works, the Kubernetes tests skip when no API server is reachable, the Kubernetes workload tests skip unless `RUN_K8S_WORKLOADS=1`, and the Terraform tests skip when `terraform` is not installed. CI sets `REQUIRE_DOCKER`, `REQUIRE_SYSTEMD`, `REQUIRE_KUBERNETES`, `REQUIRE_TERRAFORM`, and `RUN_K8S_WORKLOADS` to `1`, which turn those skips into failures. The tests create and delete the namespaces `es-demo` and `es-demo-outside`; do not point `KUBECONFIG` at a cluster where those names are in use.

## Recorded result

On 2026-12-07 in a Linux container with Docker Engine 29.9.3 (Compose 5.7.1, Buildx 0.39.0, BuildKit 0.34.2, containerd image store), systemd 255, OpenSSL 3.0.13, Python 3.13.18, Terraform 1.17.3, and kubectl 1.37.3 against a k3s 1.37.3 API server: 36 passed and 5 skipped (the live systemd test, which needs systemd as PID 1, and the four Kubernetes workload tests, because pods cannot run in that container). The SBOM was generated by Syft 1.57.2 inside BuildKit. Images: `python:3.14-slim-trixie` (Python 3.14.10) and `nginx:1.30.8-alpine`, both pinned by digest. Tools: actionlint 1.7.12, zizmor 1.33.1, ShellCheck 0.11.0, pytest 9.2.0, Ruff 0.17.6, mypy 2.4.1 (strict). Terraform providers: hashicorp/aws 6.75.0, installed from a local filesystem mirror and checked against the committed lock file.

The first CI run of the Docker, nginx, Actions, and systemd tests (commit `9b9e486`) passed all 27 on the GitHub-hosted runner, including the live systemd test. With Kubernetes and Terraform added (commit `929af0a`), CI passed all 36 with nothing skipped: Docker 29.4.2, systemd 259, Terraform 1.17.3, kind 0.33.0 running Kubernetes 1.37.0, and kubectl 1.37.3. With the build-evidence and rollout tests (commit `c58f9a8`), CI passed all 41, on Buildx 0.39.1 with the containerd image store.

Mutations tried, each of which failed as intended:

- Removing `always` from the security headers (the 404 and 413 checks failed).
- Removing the security-header `include` from the `/static/` location, which has its own `add_header` (two tests failed: nginx drops inherited `add_header` directives when a location defines any).
- `proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for` (the spoofed address reached the app).
- `server_tokens on` (the version check failed).
- Removing `USER 10001:10001` from the Dockerfile (the non-root test failed).
- Unpinning `actions/checkout` in `good.yml` (zizmor reported `unpinned-uses`).
- Removing `SystemCallFilter`, `ProtectSystem`, and `CapabilityBoundingSet` from the unit (exposure rose to 4.3 and the threshold test failed).
- Removing `allowPrivilegeEscalation: false` from the Deployment (the server dry-run returned a PodSecurity warning and the no-warnings test failed).
- `StringLike` instead of `StringEquals` in the deploy role's trust policy (the trust-policy run failed).
- `restrict_public_buckets = false` (the private-bucket run failed).
- `s3:*` in the deploy role's policy (the no-wildcard run failed).
- A repository validation pattern that accepts `*` (the `expect_failures` run failed, because the wildcard was accepted).
- A governance-mode vault lock (no `changeable_for_days`), the data key on the backup vault, no same-region precondition, a retention lower bound of 1 day, and a backup plan without the cross-region copy (each failed one `terraform test` run).

One mutation did not fail: removing `proxy_http_version 1.1` and `proxy_set_header Connection ""`. nginx 1.30 already defaults to HTTP/1.1 with keepalive towards upstreams; earlier releases used HTTP/1.0 and closed each upstream connection. The example keeps both lines so the intent survives a downgrade.

## Limits

- One machine and one architecture (linux/amd64). Images were not scanned or signed here; the Docker guide covers both.
- The TLS certificate is self-signed and generated per run. Certificate issuance, renewal, and OCSP are not exercised.
- The rate limit is per client address on one nginx instance; it does not coordinate across replicas.
- The live systemd test runs only on hosts with systemd as PID 1, so the local run covers the static analysis only; CI covers the live run.
- The Kubernetes workload and NetworkPolicy tests run only in CI, on a kind cluster whose default network plugin enforces NetworkPolicy (they passed there on kind 0.33.0). Locally only admission was exercised, against a k3s API server that could not run pods. Results on another network plugin (Calico, Cilium, a managed cloud CNI) are not verified here.
- The Terraform module is never applied: the AWS provider is mocked, so the tests check the configuration Terraform would send, not AWS's response. No backup, copy, or restore has actually run, and the vault locks' immutability is AWS's documented behavior, not observed here. IAM policy evaluation, S3 Block Public Access at the account level, and KMS key policies are not exercised. A real plan against an account, with a policy check such as IAM Access Analyzer, is the next level of evidence.
- The supply-chain tests check provenance and SBOM contents, not signatures: nothing is signed or pushed to a registry, so promotion by digest and signature verification at deployment are documented but not exercised. Reproducibility was checked on one builder and one machine.
- The rollout test uses the plain Deployment controller, which stops a bad rollout but does not roll back by itself; automated canary analysis is not exercised.
- The cloud platforms guide has no example of its own; its OpenID Connect and storage controls are the ones this Terraform module tests on AWS only.
