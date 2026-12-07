---
id: technology.infrastructure.kubernetes
status: draft
owner: Infrastructure Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Kubernetes

## Version context

- Status on 2026-12-07 (kubernetes.io/releases): the maintained minor versions are **1.37** (1.37.3, end of life 2027-10-28), **1.36** (1.36.7, end of life 2027-06-28), and **1.35** (1.35.11, end of life 2027-02-28). Each minor release gets about 14 months of patches (roughly a year of standard support plus the upgrade window), and a new minor ships about every four months. Managed services (EKS, GKE, AKS) publish their own calendars, often with paid extended support.
- Upgrade one minor version at a time, control plane first, and keep `kubectl` and node versions within the [version-skew policy](https://kubernetes.io/releases/version-skew-policy/). Check the deprecated-API migration guide before every upgrade.
- Recent changes that affect platform choices:
  - The kubelet now refuses to start on cgroup v1 hosts by default. This example could not create a kind cluster in a cgroup v1 container for that reason; use cgroup v2 nodes.
  - The community **ingress-nginx** controller was retired in March 2026. Plan for a maintained controller, preferably one that implements the Gateway API.
- Tested: kubectl 1.37.3 against a k3s 1.37.3 API server locally (admission and validation), and kind 0.33.0 with Kubernetes 1.37 in CI (workloads and network policy). See [infrastructure examples](../../examples/infrastructure/README.md).

## Recommended architecture and structure

- Workload types: Deployments for stateless replicas, StatefulSets only for stable identity and storage, Jobs and CronJobs for bounded work, DaemonSets for per-node agents. Prefer managed databases over StatefulSets unless you can operate the database.
- Namespaces separate teams and environments within a cluster; they are not a hard security boundary. Use separate clusters (or strong multi-tenancy tooling) for untrusted tenants, regulated workloads, or very different trust levels.
- Keep manifests in Git and deploy them with a reviewed pipeline or a GitOps controller (Argo CD, Flux). Render Helm or Kustomize output in CI and review the rendered manifests, not only the templates.
- Use the Gateway API for new north-south routing, and a service mesh only when you need its features (mutual TLS everywhere, traffic policy) and can operate it.

## Conventions

- Every container sets resource requests (for scheduling) and a memory limit (CPU limits are optional and can cause throttling). Use `startupProbe` for slow starts, `readinessProbe` to gate traffic, and a `livenessProbe` only for states the process cannot recover from; a liveness probe that checks a downstream dependency restarts healthy pods during that dependency's outage.
- Set `terminationGracePeriodSeconds` above the time the app needs to drain, and handle `SIGTERM` (see the [Docker guide](docker.md)); the full sequence (fail readiness, keep serving through a `preStop` delay, then drain) is in [overload and graceful degradation](../../12-reliability-and-sre/overload-and-degradation.md). Use `maxUnavailable: 0` rolling updates for services that must stay up, a PodDisruptionBudget for voluntary disruptions (node drains), and topology spread constraints across nodes and zones.
- Reference images by digest in production, with `imagePullPolicy: IfNotPresent`. Label everything with the recommended `app.kubernetes.io/*` labels.
- Configuration comes from ConfigMaps and Secrets mounted as files or environment variables; roll pods when configuration changes (checksum annotations or a GitOps controller).

## Dependencies and security

- **Pod Security Admission:** label namespaces with `pod-security.kubernetes.io/enforce: restricted` (pin `enforce-version`) unless a workload documents why it needs `baseline`. The restricted profile requires non-root, `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`, and a `RuntimeDefault` or `Localhost` seccomp profile. Admission checks **Pods**, not Deployments: in the example, an unsafe Deployment was accepted with only a warning, and its ReplicaSet then failed to create any pod. Check that pods exist after a rollout, not only that `kubectl apply` succeeded.
- **NetworkPolicy:** start from a default-deny policy for ingress and egress in each namespace, then allow specific flows, including DNS egress. Policies are only enforced if the network plugin supports them; test it. Ingress rules with only a `podSelector` match pods in the same namespace, which the example's test confirms.
- **RBAC and service accounts:** one service account per workload, `automountServiceAccountToken: false` unless the pod calls the API, no `cluster-admin` for workloads, and no wildcard verbs or resources. Use the cloud provider's workload identity (IRSA or EKS Pod Identity, GKE Workload Identity, AKS Workload Identity) instead of cloud keys in Secrets.
- **Secrets:** enable encryption at rest for Secrets (KMS provider), restrict `get`/`list` on Secrets, and prefer an external secret store with a CSI driver or an operator. Never commit plain Secret manifests; use sealed or encrypted secrets in Git.
- **Supply chain and admission policy:** allow images only from trusted registries, require signatures where you can verify them, and enforce rules with ValidatingAdmissionPolicy (built in, CEL-based) or a policy engine such as Kyverno or Gatekeeper.
- Keep the API server private where possible, enable audit logging, and patch the control plane and nodes on the support schedule.

## Testing and performance

- Validate manifests against the real API server with `kubectl apply --dry-run=server`: this runs schema validation and admission, including Pod Security. The example asserts its manifests produce no Pod Security warnings, and removing `allowPrivilegeEscalation: false` made that test fail.
- Test behavior on a disposable cluster (kind, k3d, or a test namespace): rollout completes, pods run as the expected user on a read-only filesystem, the disruption budget allows one eviction, and network policy admits only the intended clients. Test upgrades and restores (etcd or Velero backups) on a schedule.
- Autoscale on signals that reflect load (CPU for CPU-bound services, request rate or queue depth through custom metrics), with minimum replicas for availability and maximums for cost. Watch CPU throttling, OOM kills, restarts, pending pods, and DNS latency.

## Deployment and anti-patterns

- Roll out with readiness gates and automatic rollback on failed health checks (progressive delivery with Argo Rollouts or Flagger where risk warrants it). Keep at least two replicas across nodes for anything user-facing.
- Anti-patterns: privileged pods, root containers, or `hostPath` mounts for applications; workloads with `cluster-admin`; mutable `latest` tags; no resource requests; liveness probes that check dependencies; namespaces without network policy; Secrets in Git; running an unsupported minor version; relying on the retired ingress-nginx; assuming `apply` succeeded means pods are running.

## Production readiness

- [ ] Supported minor version with an upgrade plan; deprecated APIs removed before upgrades.
- [ ] Namespaces enforce the restricted Pod Security profile; workloads run non-root with read-only root filesystems and no added capabilities.
- [ ] Default-deny network policies with explicit allows, verified on the cluster's network plugin.
- [ ] Least-privilege RBAC, no auto-mounted tokens without need, workload identity for cloud access, Secrets encrypted at rest.
- [ ] Requests, limits, probes, disruption budgets, and topology spread set; rollouts gated on health; backups and restores tested.

## Implementation example

```yaml
spec:
  template:
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: demo
          image: es-infra-demo:test   # production: image@sha256:...
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests: { cpu: 50m, memory: 64Mi }
            limits: { memory: 128Mi }
          readinessProbe:
            httpGet: { path: /healthz, port: http }
```

The namespace, Deployment, Service, disruption budget, network policies, and their tests are in [`examples/infrastructure/kubernetes`](../../examples/infrastructure/README.md).

## References

- [Kubernetes releases](https://kubernetes.io/releases/) and [version-skew policy](https://kubernetes.io/releases/version-skew-policy/); checked 2026-12-07.
- [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) and [Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/).
- [Network policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) and [Gateway API](https://gateway-api.sigs.k8s.io/).
- [Security checklist](https://kubernetes.io/docs/concepts/security/security-checklist/), [RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/), and [encrypting Secret data at rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/).
- [Liveness, readiness, and startup probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/).
- [Kubernetes blog: Ingress NGINX retirement](https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/).
- [kind](https://kind.sigs.k8s.io/) and [NSA/CISA Kubernetes Hardening Guide](https://media.defense.gov/2022/Aug/29/2003066362/-1/-1/0/CTR_KUBERNETES_HARDENING_GUIDANCE_1.2_20220829.PDF).
- Executable evidence: [infrastructure examples](../../examples/infrastructure/README.md).

## Last reviewed

2026-12-07
