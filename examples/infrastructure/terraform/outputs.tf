output "bucket_name" {
  description = "Artifact bucket name."
  value       = aws_s3_bucket.artifacts.bucket
}

output "deploy_role_arn" {
  description = "Role ARN for aws-actions/configure-aws-credentials (role-to-assume)."
  value       = aws_iam_role.deploy.arn
}

output "backup_vault_arns" {
  description = "Primary and recovery-region backup vaults."
  value = {
    primary = aws_backup_vault.primary.arn
    dr      = aws_backup_vault.dr.arn
  }
}
