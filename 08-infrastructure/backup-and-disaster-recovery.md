---
id: infrastructure.backup-and-disaster-recovery
status: draft
owner: Infrastructure Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Backup and disaster recovery

## Objective

Recover service and data within agreed objectives after losing an instance, a zone, a region, an account, or a provider, and after deliberate destruction by ransomware, a malicious insider, or an attacker holding administrator credentials.

## Scope

Covers recovery objectives, disaster-recovery strategies, backup architecture (isolation, immutability, keys, copies), rebuilding infrastructure from code, failover and failback, and recovery drills. Database-specific backups, point-in-time recovery, and retention are in [backup, recovery, and retention](../05-databases/backup-recovery-and-retention.md); responding to the incident itself is in [incident management](../12-reliability-and-sre/incident-management.md).

## Current context (checked 2026-12-07)

- **Immutable backup vaults** are available on all three large clouds. AWS Backup Vault Lock has a governance mode (removable by users with sufficient permissions) and a compliance mode, which becomes permanent after a grace time of at least 3 days: after that, the vault and its lock "cannot be changed or deleted by any user or by AWS", and recovery points stay until their retention ends. Azure Backup immutable vaults can be enabled and then locked, and the lock is irreversible. Google Cloud Backup and DR backup vaults enforce a minimum retention that, once locked past its effective date, nobody can reduce, not even a project owner.
- **AWS logically air-gapped vaults** can be the primary target of backup plans since November 2025 (before that they held copies only), with cross-region database snapshot copies added in February 2026 and Amazon EKS support in March 2026.
- **Restore testing** is a managed feature in AWS Backup: it restores recovery points on a schedule and reports the result. Other platforms need a scheduled job that does the same.
- AWS describes four disaster-recovery strategies, from cheapest and slowest to costliest and fastest: backup and restore, pilot light, warm standby, and multi-site active/active.

## Engineering principles

- **Recovery objectives come from the business, then drive the design.** The recovery time objective (RTO) is how long the service may be down; the recovery point objective (RPO) is how much recent data may be lost. Agree them per service, then choose the cheapest strategy that meets them.
- **Assume the attacker has your administrator credentials.** Backups that an administrator can delete are not protection against ransomware or a compromised account. At least one copy must be immutable and outside the production account's control.
- **Replication is not backup.** Replicas and multi-region writes copy deletions and corruption within seconds. Only point-in-time copies with retention let you go back to before the damage.
- **Untested recovery does not exist.** Measure actual restore and failover times in drills, and compare them with the objectives.

## Requirements

1. **Objectives per service.** Record RTO, RPO, and the recovery strategy for every production service and data store, with an owner, in the service's documentation or catalog.
2. **Three copies, two media or services, one off-site, one immutable.** Keep production data plus at least two backups; one in another region (or provider) and one in a vault that cannot be shortened or deleted before its retention ends (vault lock in compliance mode, an irreversibly locked immutable vault, or object lock in compliance mode).
3. **Separate control.** Store immutable backups in a separate account or project with its own administrators, its own encryption keys, and no standing access from production identities. Losing the production account, or its key, must not lose the backups.
4. **Backup keys are recoverable.** Encryption keys for backups are protected from deletion (deletion windows, key policies, separate administrators), rotated, and their recovery is part of the drill. An encrypted backup without its key is lost data.
5. **Infrastructure can be rebuilt from code.** Networks, identities, clusters, and services are defined in infrastructure as code, with state backed up, so the recovery region can be created or scaled in a known time. Record how long it takes.
6. **Retention fits the locks.** Backup plans keep data at least as long as the vault's minimum and no longer than its maximum: a retention outside the lock bounds makes every backup job fail. Watch the opposite risk too: a recovery point retained "forever" in a compliance-locked vault can never be deleted and is billed forever.
7. **Monitoring and alerts.** Alert on failed or missed backup and copy jobs, on recovery points older than the RPO, on lock or policy changes, and on unusual deletion attempts.
8. **Drills.** Restore a sample of each backup type on a schedule (automated where possible), run a full failover or rebuild exercise at least yearly for critical services, and record actual RTO and RPO against the objectives. Include a drill that assumes the production account is compromised.

## Disaster-recovery strategies

| Strategy | What runs in the recovery region | Typical recovery | Cost |
| --- | --- | --- | --- |
| Backup and restore | Nothing; backups are copied there. | Hours to a day: rebuild infrastructure from code, restore data. RPO is the backup interval. | Lowest |
| Pilot light | Data stores replicating continuously; compute is defined but scaled to zero. | Tens of minutes to hours: scale up compute, switch traffic. RPO near the replication lag. | Low |
| Warm standby | A scaled-down copy of the full stack serving no or little traffic. | Minutes: scale up and switch traffic. | Medium |
| Multi-site active/active | Full capacity serving traffic in several regions. | Near zero for regional failure; data corruption still needs backups. | Highest, and the most complex |

The recovery-time ranges are orders of magnitude, not guarantees; measure your own in drills. Automatic failover is fast but can trigger on false alarms; many teams automate the mechanics and keep the decision with a person.

## Recommended practices

- Copy backups to a logically air-gapped or separate-account vault, and share it with a recovery account only during a restore.
- Tag resources by backup policy and select them by tag, so new resources are protected by default; alert on production resources without a backup tag.
- Keep runbooks for failover and failback, with the commands, the people who can approve, and the order of dependencies (identity and DNS first, then data, then services).
- Plan failback before failing over: data written in the recovery region has to come back.
- Keep a printed or offline copy of the emergency contacts and the first steps of the runbook, in case the systems that hold them are down.

## Implementation examples

The tested [Terraform module](../examples/infrastructure/README.md) backs up its artifact bucket into a compliance-locked vault with its own key, copies every recovery point to a second region, and runs a monthly restore test (AWS provider 6, which sets the region per resource):

```hcl
resource "aws_backup_vault_lock_configuration" "primary" {
  backup_vault_name   = aws_backup_vault.primary.name
  changeable_for_days = 3 # compliance mode: permanent after three days
  min_retention_days  = 7
  max_retention_days  = 365
}

resource "aws_backup_plan" "daily" {
  name = "${var.name}-daily"
  rule {
    rule_name         = "daily"
    target_vault_name = aws_backup_vault.primary.name
    schedule          = "cron(0 5 * * ? *)"
    lifecycle { delete_after = var.backup_retention_days }
    copy_action {
      destination_vault_arn = aws_backup_vault.dr.arn # in var.dr_region
      lifecycle { delete_after = var.backup_retention_days }
    }
  }
}
```

Its seven `terraform test` runs, against a mocked provider, check that both vault locks are in compliance mode, that every backup is copied to the recovery-region vault, that retention fits inside the lock bounds, that the vaults use their own keys rather than the data key, and that restore tests cover the bucket; and they confirm that a retention shorter than the lock allows and a recovery region equal to the primary region are both rejected. Five configuration mutations (governance mode, the data key on the vault, no region check, a lower retention bound, no copy) each failed a run.

## Anti-patterns

- Backups in the same account, with the same administrators and the same key, as the data they protect.
- Relying on replication, snapshots kept for a few days, or versioning alone as the backup strategy.
- Recovery objectives that nobody measured, or a DR plan that has never been exercised.
- Restores that have only been tested for single files, never for a whole service.
- Manual, undocumented infrastructure that cannot be recreated in another region.
- Locking a vault in compliance mode before checking retention and cost: the lock cannot be undone.

## Security considerations

Backups contain the same sensitive data as production and need the same classification, encryption, and access control, with stricter rules for deletion. Restores are a data-exfiltration path: restricting who can restore, and where to, matters as much as who can delete. Log and alert on restore jobs. Check the legal and contractual rules for data residency before choosing a recovery region.

## Performance considerations

Restore time is dominated by data volume and throughput: large restores can take far longer than the backup took. Measure it, and use snapshots, incremental restores, or warm replicas where the RTO is short. Cross-region copies add transfer cost and lag; include both in the RPO and the budget.

## Testing requirements

- Test the backup configuration as code (as the example's `terraform test` runs do), including negative cases.
- Run restore tests on a schedule and alert on failures; validate restored data, not only that a restore job finished.
- Run failover and rebuild drills with measured timings, and repeat them after major architecture changes.

## AI agent instructions

Never delete backups, recovery points, vaults, or keys, never change retention or vault locks, and never start a failover without explicit authorization. When proposing a change to data stores, state how they are backed up and how they would be restored. Do not apply a compliance-mode lock without a human confirming the retention and cost.

## Verification checklist

- [ ] RTO, RPO, and strategy recorded and owned for every production service.
- [ ] One immutable copy in a separate account or vault with its own key; one copy in another region.
- [ ] Retention fits lock bounds; no indefinite retention in compliance-locked vaults.
- [ ] Infrastructure rebuildable from code in the recovery region, with measured time.
- [ ] Backup, copy, and restore-test failures alert an owner.
- [ ] Drills run on schedule with measured RTO and RPO, including a compromised-account scenario.

## References

- [AWS Backup Vault Lock](https://docs.aws.amazon.com/aws-backup/latest/devguide/vault-lock.html)
- [AWS Backup: backing up directly to a logically air-gapped vault](https://aws.amazon.com/about-aws/whats-new/2025/11/aws-backup-direct-to-logically-air-gapped-vault) (November 2025)
- [Disaster Recovery of Workloads on AWS: recovery options in the cloud](https://docs.aws.amazon.com/whitepapers/latest/disaster-recovery-workloads-on-aws/disaster-recovery-options-in-the-cloud.html)
- [Azure Backup immutable vaults](https://learn.microsoft.com/azure/backup/backup-azure-immutable-vault-concept)
- [Google Cloud Backup and DR backup vaults](https://docs.cloud.google.com/backup-disaster-recovery/docs/concepts/backup-vault)
- [NIST SP 800-34 Rev. 1: Contingency Planning Guide for Federal Information Systems](https://www.nist.gov/publications/contingency-planning-information-systems-updated-guide-federal-organizations)
- [CISA #StopRansomware guide](https://www.cisa.gov/stopransomware/ransomware-guide)

## Last reviewed

2026-12-07
