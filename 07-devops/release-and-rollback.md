---
id: delivery.release-and-rollback
status: draft
owner: DevOps Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Release and rollback

## Objective

Release changes in small, observable steps that stop by themselves when health degrades, with a recovery path that has been exercised before it is needed.

## Scope

Covers deployment strategies, health gates, feature flags, database and API compatibility during rollout, rollback and roll-forward, release records, and delivery metrics. Building and signing the artifact is in [CI pipelines and supply chain](ci-and-supply-chain.md). Schema changes are detailed in [migrations and schema evolution](../05-databases/migrations-and-schema-evolution.md); incident handling is in [incident management](../12-reliability-and-sre/incident-management.md); the final gate is the [release readiness checklist](../16-checklists/release-readiness.md).

## Engineering principles

- **Deploying is not releasing.** Deploy code dark behind a flag or to a small share of traffic, then release it to users when the signals are good.
- **Every release is a hypothesis.** Decide before the rollout which signals mean "continue" and which mean "stop", and let automation act on them.
- **Rollback restores behavior, not the world.** Reverting the code does not undo data written by the new version, messages it published, emails it sent, or schema changes it made. Plan for those before releasing.
- **Small batches.** Smaller changes are easier to review, roll out, diagnose, and revert. Delivery research (DORA) consistently finds that throughput and stability improve together.

## Deployment strategies

| Strategy | How it works | Use when | Watch out for |
| --- | --- | --- | --- |
| Rolling update | Replace instances a few at a time, gated on readiness. | Stateless services with backward-compatible changes. | Old and new versions serve together during the rollout. Set `maxUnavailable: 0` (or equivalent) so capacity never drops. |
| Blue-green | Run the new version beside the old one, switch traffic at once, keep the old one ready to switch back. | Fast, whole switchover with a quick way back. | Double capacity during the switch; shared databases still need compatible schemas. |
| Canary | Send a small share of traffic (or a cohort) to the new version, compare its signals with the old version, then widen in steps. | User-facing services with enough traffic to compare. | Needs per-version metrics and a minimum sample before judging; sticky sessions can skew cohorts. |
| Feature flag | Ship the code off, then turn it on for chosen users, percentages, or tenants. | Separating deployment from release; kill switches for risky features. | Flags are configuration with production impact: audit changes, give each flag an owner and removal date. |

## Requirements

1. **Define health gates before the rollout:** the metrics (error rate, latency percentiles, saturation, business signals such as checkout success), the comparison (against the previous version or a baseline), the thresholds, and the observation time per step.
2. **Make the platform stop a bad rollout by itself.** At minimum, readiness-gated rolling updates with a progress deadline; for user-facing services, canary analysis or automated rollback on failed gates (Argo Rollouts, Flagger, cloud deployment services, or equivalent). In the example, a version that never became ready stopped the rollout at one surge pod, both old pods stayed ready, and the Deployment reported `ProgressDeadlineExceeded` after 30 seconds.
3. **Keep old and new versions compatible** while both run: APIs accept old and new request shapes, messages are versioned, and database changes follow expand, migrate, contract, with each step deployed separately.
4. **Have a tested way back for every release:** a rollback to the previous artifact digest (`kubectl rollout undo`, a blue-green switch, a flag off) for code, and a forward fix or restore plan for data. Exercise the rollback path regularly, not only during incidents. In the example, `rollout undo` restored the previous template and the rollout completed with two ready pods.
5. **Record every release:** artifact digest, commit, change description, who approved it, when each stage started and ended, and the gate results. Link it to the change request or pull request.
6. **Match approval to risk.** Low-risk changes that pass automated gates deploy without manual approval; high-risk changes (schema contractions, authentication, payments, infrastructure) get a named reviewer, a release window with people available, and an explicit rollback decision point.
7. **Verify after release:** synthetic checks and real-user signals confirm the change works for users, and the team watching the release knows when it is complete.

## Recommended practices

- Deploy during working hours for the team that owns the service, and avoid stacking several risky changes in one release.
- Use one deployment pipeline for all environments, differing only in configuration and gates.
- Keep the previous version's artifact and configuration available until the new version has run through a full business cycle.
- Remove feature flags once a feature is fully released; stale flags hide dead code paths and surprise people during incidents.
- Track the five DORA software-delivery metrics: change lead time, deployment frequency, and failed deployment recovery time (throughput), and change fail rate and deployment rework rate (instability). Use them to find bottlenecks in your own process, not to compare teams.
- Use release freezes sparingly and with an exception path; long freezes tend to produce larger, riskier releases afterwards.

## Implementation examples

The rollout test in the [infrastructure example](../examples/infrastructure/README.md) (run on a kind cluster in CI):

```yaml
spec:
  replicas: 2
  progressDeadlineSeconds: 30        # declare the rollout failed after 30 s without progress
  strategy:
    rollingUpdate:
      maxUnavailable: 0              # never drop below two ready pods
      maxSurge: 1                    # add one new pod at a time
  template:
    spec:
      containers:
        - name: app
          readinessProbe:
            httpGet: {path: /healthz, port: 8080}
```

```bash
kubectl rollout status deployment/rollout --timeout=120s
# error: deployment "rollout" exceeded its progress deadline
kubectl rollout undo deployment/rollout
kubectl rollout status deployment/rollout --timeout=120s
```

The plain Deployment controller only stops a bad rollout; it does not roll back by itself. Automatic rollback needs a progressive-delivery controller or a pipeline step that runs `rollout undo` when the status check fails.

## Anti-patterns

- Big-bang releases of many changes at once, at the end of the day or before a holiday.
- Rollouts without readiness gates or progress deadlines, so a broken version replaces every instance.
- A rollback plan that has never been tried, or that assumes data can be reverted with the code.
- Destructive schema changes shipped in the same release as the code that stops using the old schema.
- Feature flags without owners, audit history, or removal dates.
- Judging a canary on averages over a few minutes of low traffic.
- Manual, undocumented deployment steps.

## Security considerations

Deployment credentials can change production: keep them in the deploy stage only, scoped per environment, and require protected environments or approvals for production. Verify artifact signatures or provenance before deployment. Feature-flag systems are production control planes: protect their admin access, audit changes, and make sure a flag cannot bypass authorization. Rollback can reintroduce fixed vulnerabilities; check what the previous version contained before rolling back across a security fix.

## Performance considerations

New versions can change resource use: watch CPU, memory, connection counts, and query load during canaries, not only errors. Surge pods need spare capacity or quota; a rollout can stall because the cluster cannot schedule the extra pod. Warm caches and connection pools before shifting large traffic shares.

## Testing requirements

- Test the rollout and rollback mechanism itself in a non-production environment: a deliberately broken version must be stopped by the gates, and rollback must restore service.
- Test that the previous version still works against the database after each expand step.
- Run game days for the rollback of a risky release, including the data part.

## AI agent instructions

Never trigger a production deployment, change traffic weights, flip production feature flags, or roll back without explicit authorization. When preparing a release, state the health gates, the rollback command or procedure, and what rollback cannot undo. Report the observed rollout state, not the expected one.

## Verification checklist

- [ ] Strategy chosen for the service's risk and topology; health gates and thresholds written down.
- [ ] Rollouts gated on readiness with a progress deadline; capacity kept during rollout.
- [ ] Old and new versions compatible; schema changes split into expand, migrate, contract.
- [ ] Rollback tested; data and side effects that rollback cannot undo have a plan.
- [ ] Release recorded with digest, commit, approvals, and gate results.
- [ ] Delivery metrics tracked and reviewed by the team.

## References

- [Kubernetes Deployments: rolling updates, progress deadline, rollback](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [DORA's software delivery performance metrics](https://dora.dev/guides/dora-metrics/history/)
- [Google SRE workbook: Canarying releases](https://sre.google/workbook/canarying-releases/)
- [Argo Rollouts](https://argoproj.github.io/argo-rollouts/) and [Flagger](https://flagger.app/)
- [Martin Fowler: Feature toggles](https://martinfowler.com/articles/feature-toggles.html)

## Last reviewed

2026-12-07
