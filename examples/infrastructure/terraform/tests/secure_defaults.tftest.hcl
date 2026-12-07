# Runs entirely offline: the AWS provider is mocked, so no credentials or account are needed.
mock_provider "aws" {
  # Realistic ARNs, so policies that reference them are well-formed.
  mock_resource "aws_s3_bucket" {
    defaults = { arn = "arn:aws:s3:::example-artifacts" }
  }
  mock_resource "aws_kms_key" {
    defaults = { arn = "arn:aws:kms:us-east-1:111122223333:key/00000000-0000-0000-0000-000000000000" }
  }
  mock_resource "aws_iam_openid_connect_provider" {
    defaults = { arn = "arn:aws:iam::111122223333:oidc-provider/token.actions.githubusercontent.com" }
  }
  mock_resource "aws_iam_role" {
    defaults = { arn = "arn:aws:iam::111122223333:role/es-demo-deploy" }
  }
  mock_resource "aws_backup_vault" {
    defaults = { arn = "arn:aws:backup:us-east-1:111122223333:backup-vault:es-demo" }
  }
}

variables {
  name               = "es-demo"
  github_repository  = "acme/shop"
  github_environment = "production"
  dr_region          = "us-west-2"
  tags               = { owner = "platform", cost-center = "1234" }
}

run "bucket_is_private_encrypted_and_versioned" {
  command = apply

  assert {
    condition = alltrue([
      aws_s3_bucket_public_access_block.artifacts.block_public_acls,
      aws_s3_bucket_public_access_block.artifacts.block_public_policy,
      aws_s3_bucket_public_access_block.artifacts.ignore_public_acls,
      aws_s3_bucket_public_access_block.artifacts.restrict_public_buckets,
    ])
    error_message = "Every public access block setting must be on."
  }
  assert {
    condition     = one(aws_s3_bucket_ownership_controls.artifacts.rule).object_ownership == "BucketOwnerEnforced"
    error_message = "ACLs must be disabled."
  }
  assert {
    condition     = one(aws_s3_bucket_versioning.artifacts.versioning_configuration).status == "Enabled"
    error_message = "Versioning must be on so overwritten or deleted artifacts can be recovered."
  }
  assert {
    condition     = one(one(aws_s3_bucket_server_side_encryption_configuration.artifacts.rule).apply_server_side_encryption_by_default).sse_algorithm == "aws:kms"
    error_message = "Objects must be encrypted with the module's KMS key."
  }
  assert {
    condition     = aws_kms_key.artifacts.enable_key_rotation
    error_message = "KMS key rotation must be on."
  }
  assert {
    condition     = !aws_s3_bucket.artifacts.force_destroy
    error_message = "force_destroy would let a plan delete every object."
  }
}

run "bucket_policy_denies_plain_http" {
  command = apply

  assert {
    condition = anytrue([
      for statement in jsondecode(aws_s3_bucket_policy.artifacts.policy).Statement :
      statement.Effect == "Deny" && statement.Condition.Bool["aws:SecureTransport"] == "false"
    ])
    error_message = "The bucket policy must deny requests that do not use TLS."
  }
}

run "deploy_role_trusts_one_repository_and_environment" {
  command = apply

  assert {
    condition     = jsondecode(aws_iam_role.deploy.assume_role_policy).Statement[0].Condition.StringEquals["token.actions.githubusercontent.com:sub"] == "repo:acme/shop:environment:production"
    error_message = "The trust policy must name exactly one repository and environment."
  }
  assert {
    condition     = jsondecode(aws_iam_role.deploy.assume_role_policy).Statement[0].Condition.StringEquals["token.actions.githubusercontent.com:aud"] == "sts.amazonaws.com"
    error_message = "The trust policy must check the token audience."
  }
  assert {
    condition     = !strcontains(aws_iam_role.deploy.assume_role_policy, "StringLike")
    error_message = "Wildcard matching in the trust policy lets other repositories or branches assume the role."
  }
}

run "deploy_role_has_no_wildcard_actions" {
  command = apply

  assert {
    condition = alltrue(flatten([
      for statement in jsondecode(aws_iam_role_policy.deploy.policy).Statement : [
        for action in statement.Action : !strcontains(action, "*")
      ]
    ]))
    error_message = "Grant named actions only; no service:* or * actions."
  }
}

run "rejects_a_wildcard_repository" {
  command = plan
  variables {
    github_repository = "acme/*"
  }
  expect_failures = [var.github_repository]
}

run "rejects_missing_ownership_tags" {
  command = plan
  variables {
    tags = { owner = "platform" }
  }
  expect_failures = [var.tags]
}
