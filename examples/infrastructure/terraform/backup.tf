# Backups that someone holding stolen administrator credentials cannot shorten or delete: vaults with
# their own KMS keys and a compliance-mode vault lock, a daily plan that copies every recovery point
# to a second region, and a monthly restore test that proves the artifact bucket can be recovered.
#
# AWS provider 6 sets the region per resource, so the second-region resources need no provider alias.

data "aws_region" "current" {}

locals {
  # The vault lock rejects backup and copy jobs whose retention falls outside these bounds.
  vault_min_retention_days = 7
  vault_max_retention_days = 365
}

resource "aws_kms_key" "backups" {
  description             = "${var.name} backup encryption"
  enable_key_rotation     = true
  deletion_window_in_days = 30
  tags                    = var.tags
}

resource "aws_kms_key" "backups_dr" {
  region                  = var.dr_region
  description             = "${var.name} backup encryption (recovery region)"
  enable_key_rotation     = true
  deletion_window_in_days = 30
  tags                    = var.tags
}

resource "aws_backup_vault" "primary" {
  name          = "${var.name}-primary"
  kms_key_arn   = aws_kms_key.backups.arn
  force_destroy = false
  tags          = var.tags
}

resource "aws_backup_vault" "dr" {
  region        = var.dr_region
  name          = "${var.name}-dr"
  kms_key_arn   = aws_kms_key.backups_dr.arn
  force_destroy = false
  tags          = var.tags

  lifecycle {
    precondition {
      condition     = var.dr_region != data.aws_region.current.region
      error_message = "The recovery vault must be in a different region from the primary resources."
    }
  }
}

# Compliance mode: setting changeable_for_days makes the lock permanent after that many days. Until
# then it can be changed or removed, so review it in that window. Afterwards, no user and not AWS can
# remove it, and recovery points cannot be deleted before their retention ends.
resource "aws_backup_vault_lock_configuration" "primary" {
  backup_vault_name   = aws_backup_vault.primary.name
  changeable_for_days = 3
  min_retention_days  = local.vault_min_retention_days
  max_retention_days  = local.vault_max_retention_days
}

resource "aws_backup_vault_lock_configuration" "dr" {
  region              = var.dr_region
  backup_vault_name   = aws_backup_vault.dr.name
  changeable_for_days = 3
  min_retention_days  = local.vault_min_retention_days
  max_retention_days  = local.vault_max_retention_days
}

resource "aws_backup_plan" "daily" {
  name = "${var.name}-daily"

  rule {
    rule_name         = "daily"
    target_vault_name = aws_backup_vault.primary.name
    schedule          = "cron(0 5 * * ? *)"
    start_window      = 60
    completion_window = 360

    lifecycle {
      delete_after = var.backup_retention_days
    }

    copy_action {
      destination_vault_arn = aws_backup_vault.dr.arn

      lifecycle {
        delete_after = var.backup_retention_days
      }
    }
  }

  tags = var.tags
}

resource "aws_iam_role" "backup" {
  name = "${var.name}-backup"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "backup.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
  tags = var.tags
}

resource "aws_iam_role_policy_attachment" "backup" {
  for_each = toset([
    "service-role/AWSBackupServiceRolePolicyForBackup",
    "service-role/AWSBackupServiceRolePolicyForRestores",
    "AWSBackupServiceRolePolicyForS3Backup",
    "AWSBackupServiceRolePolicyForS3Restore",
  ])
  role       = aws_iam_role.backup.name
  policy_arn = "arn:aws:iam::aws:policy/${each.value}"
}

resource "aws_backup_selection" "artifacts" {
  name         = "${var.name}-artifacts"
  plan_id      = aws_backup_plan.daily.id
  iam_role_arn = aws_iam_role.backup.arn
  resources    = [aws_s3_bucket.artifacts.arn]
}

# A backup that has never been restored is a hope, not a backup. AWS Backup restores the latest
# recovery point into a temporary resource on schedule and reports whether the restore succeeded.
resource "aws_backup_restore_testing_plan" "monthly" {
  name                = replace("${var.name}_restore_test", "-", "_")
  schedule_expression = "cron(0 6 1 * ? *)"

  recovery_point_selection {
    algorithm             = "LATEST_WITHIN_WINDOW"
    include_vaults        = [aws_backup_vault.primary.arn]
    recovery_point_types  = ["SNAPSHOT"]
    selection_window_days = 7
  }

  tags = var.tags
}

resource "aws_backup_restore_testing_selection" "artifacts" {
  name                      = replace("${var.name}_artifacts", "-", "_")
  restore_testing_plan_name = aws_backup_restore_testing_plan.monthly.name
  protected_resource_type   = "S3"
  iam_role_arn              = aws_iam_role.backup.arn
  protected_resource_arns   = [aws_s3_bucket.artifacts.arn]
}
