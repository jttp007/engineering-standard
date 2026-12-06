---
id: technology.infrastructure.kubernetes
status: draft
owner: Infrastructure Engineering
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Kubernetes

## Version context

Pin cluster minor version, client tools, API versions, and add-ons; Kubernetes supports a rolling range of minor releases, so check the current official version-skew policy and provider cadence.

## Architecture and structure

Use Deployments for stateless replicas, StatefulSets only for workloads needing stable identity/storage semantics, Jobs/CronJobs for bounded work, and Services/Ingress/Gateway APIs according to the supported platform. Avoid one cluster per tiny service without isolation or compliance need.

## Conventions and dependencies

Version manifests/Helm charts/Kustomize inputs and review rendered output. Set requests/limits, readiness/liveness/startup probes, service accounts, namespaces, and disruption budgets intentionally.

## Security and testing

Apply least-privilege RBAC, Pod Security Standards, network policies, secret encryption/access controls, image provenance, admission policy, and non-root containers. Test upgrade, policy, restore, and failure scenarios in representative clusters.

## Performance and deployment

Set autoscaling based on meaningful signals and capacity limits; account for startup and dependency saturation. Roll out with health gates and rollback. Observe scheduler pressure, throttling, restarts, storage, DNS, and control-plane limits.

## Anti-patterns and production readiness

Avoid cluster-admin workloads, privileged pods, unbounded autoscaling, latest images, secrets in plain manifests, and liveness probes that restart slow dependencies. Verify upgrade, backup, RBAC, network, resource, and recovery policies.

## References

- Kubernetes security checklist: https://kubernetes.io/docs/concepts/security/security-checklist/
- Kubernetes version skew: https://kubernetes.io/releases/version-skew-policy/
- Kubernetes production environment: https://kubernetes.io/docs/setup/production-environment/

## Last reviewed

2026-12-05
