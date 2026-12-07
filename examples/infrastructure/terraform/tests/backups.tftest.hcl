# Offline checks of the backup design: the AWS provider is mocked, so nothing is created.
mock_provider "aws" {
  mock_resource "aws_s3_bucket" {
    defaults = { arn = "arn:aws:s3:::es-demo-artifacts" }
  }
  mock_resource "aws_kms_key" {
    defaults = { arn = "arn:aws:kms:us-east-1:111122223333:key/00000000-0000-0000-0000-000000000000" }
  }
  mock_resource "aws_iam_openid_connect_provider" {
    defaults = { arn = "arn:aws:iam::111122223333:oidc-provider/token.actions.githubusercontent.com" }
  }
  mock_resource "aws_iam_role" {
    defaults = { arn = "arn:aws:iam::111122223333:role/es-demo-backup" }
  }
  mock_data "aws_region" {
    defaults = { region = "us-east-1" }
  }
}

# Give each key and vault its own ARN, so the tests can tell them apart.
override_resource {
  target = aws_kms_key.backups
  values = { arn = "arn:aws:kms:us-east-1:111122223333:key/11111111-1111-1111-1111-111111111111" }
}

override_resource {
  target = aws_kms_key.backups_dr
  values = { arn = "arn:aws:kms:us-west-2:111122223333:key/22222222-2222-2222-2222-222222222222" }
}

override_resource {
  target = aws_backup_vault.primary
  values = { arn = "arn:aws:backup:us-east-1:111122223333:backup-vault:es-demo-primary" }
}

override_resource {
  target = aws_backup_vault.dr
  values = { arn = "arn:aws:backup:us-west-2:111122223333:backup-vault:es-demo-dr" }
}

variables {
  name              = "es-demo"
  github_repository = "acme/shop"
  dr_region         = "us-west-2"
  tags              = { owner = "platform", cost-center = "1234" }
}

run "vaults_are_locked_in_compliance_mode" {
  command = apply

  assert {
    condition = alltrue([
      for lock in [aws_backup_vault_lock_configuration.primary, aws_backup_vault_lock_configuration.dr] :
      lock.changeable_for_days != null && lock.changeable_for_days >= 3
    ])
    error_message = "Both vault locks must set changeable_for_days (compliance mode), at least 3 days."
  }
  assert {
    condition     = aws_backup_vault_lock_configuration.primary.min_retention_days >= 7
    error_message = "The lock must stop anyone from shortening retention below 7 days."
  }
  assert {
    condition     = !aws_backup_vault.primary.force_destroy && !aws_backup_vault.dr.force_destroy
    error_message = "force_destroy would let a plan delete the vaults' recovery points."
  }
}

run "every_backup_is_copied_to_the_recovery_region" {
  command = apply

  assert {
    condition     = one(one(aws_backup_plan.daily.rule).copy_action).destination_vault_arn == aws_backup_vault.dr.arn
    error_message = "Each recovery point must be copied to the recovery-region vault."
  }
  assert {
    condition     = aws_backup_vault.dr.region == "us-west-2" && aws_backup_vault_lock_configuration.dr.region == "us-west-2"
    error_message = "The recovery vault and its lock must be in dr_region."
  }
  assert {
    condition     = aws_backup_selection.artifacts.resources == toset([aws_s3_bucket.artifacts.arn])
    error_message = "The artifact bucket must be selected for backup."
  }
}

run "retention_fits_inside_the_vault_lock" {
  command = apply

  assert {
    condition = alltrue([
      for days in [
        one(one(aws_backup_plan.daily.rule).lifecycle).delete_after,
        one(one(one(aws_backup_plan.daily.rule).copy_action).lifecycle).delete_after,
      ] :
      days >= aws_backup_vault_lock_configuration.primary.min_retention_days &&
      days <= aws_backup_vault_lock_configuration.primary.max_retention_days
    ])
    error_message = "A retention outside the lock bounds makes every backup job fail."
  }
}

run "backups_are_encrypted_with_their_own_keys" {
  command = apply

  assert {
    condition     = aws_backup_vault.primary.kms_key_arn == aws_kms_key.backups.arn && aws_backup_vault.primary.kms_key_arn != aws_kms_key.artifacts.arn
    error_message = "Backups must not share the production data key: losing one must not lose both."
  }
  assert {
    condition     = aws_backup_vault.dr.kms_key_arn == aws_kms_key.backups_dr.arn
    error_message = "The recovery vault needs a key in its own region."
  }
  assert {
    condition     = aws_kms_key.backups.enable_key_rotation && aws_kms_key.backups_dr.enable_key_rotation
    error_message = "Backup keys must rotate."
  }
}

run "restores_are_tested_on_a_schedule" {
  command = apply

  assert {
    condition     = contains(aws_backup_restore_testing_plan.monthly.recovery_point_selection[0].include_vaults, aws_backup_vault.primary.arn)
    error_message = "Restore tests must draw recovery points from the primary vault."
  }
  assert {
    condition     = contains(aws_backup_restore_testing_selection.artifacts.protected_resource_arns, aws_s3_bucket.artifacts.arn)
    error_message = "The artifact bucket must be restored by the restore test."
  }
}

run "rejects_retention_shorter_than_the_lock_allows" {
  command = plan

  variables {
    backup_retention_days = 3
  }

  expect_failures = [var.backup_retention_days]
}

run "rejects_a_recovery_region_equal_to_the_primary" {
  command = plan

  variables {
    dr_region = "us-east-1"
  }

  expect_failures = [aws_backup_vault.dr]
}
