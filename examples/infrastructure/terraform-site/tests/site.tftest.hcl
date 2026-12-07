# Runs entirely offline: the AWS provider is mocked, so no credentials or account are needed.
mock_provider "aws" {
  mock_resource "aws_s3_bucket" {
    defaults = {
      arn                         = "arn:aws:s3:::shop-site"
      bucket_regional_domain_name = "shop-site.s3.us-east-1.amazonaws.com"
    }
  }
  mock_resource "aws_cloudfront_distribution" {
    defaults = {
      arn            = "arn:aws:cloudfront::111122223333:distribution/E1ABCDEF234567"
      domain_name    = "d111111abcdef8.cloudfront.net"
      hosted_zone_id = "Z2FDTNDATAQYW2"
    }
  }
  mock_resource "aws_acm_certificate" {
    defaults = {
      arn = "arn:aws:acm:us-east-1:111122223333:certificate/22222222-2222-2222-2222-222222222222"
      domain_validation_options = [{
        domain_name           = "www.example.com"
        resource_record_name  = "_a79865eb4cd1a6ab990a45779b4e0b96.www.example.com."
        resource_record_type  = "CNAME"
        resource_record_value = "_424c7224e9b0146f9a8808af955727d0.acm-validations.aws."
      }]
    }
  }
  mock_resource "aws_acm_certificate_validation" {
    defaults = {
      certificate_arn = "arn:aws:acm:us-east-1:111122223333:certificate/22222222-2222-2222-2222-222222222222"
    }
  }
  mock_resource "aws_wafv2_web_acl" {
    defaults = { arn = "arn:aws:wafv2:us-east-1:111122223333:global/webacl/shop-edge/33333333-3333-3333-3333-333333333333" }
  }
}

variables {
  site_name          = "shop"
  domain_name        = "www.example.com"
  zone_id            = "Z0123456789ABCDEFGHIJ"
  budget_alert_email = "billing@example.com"
  tags               = { owner = "web" }
}

run "the_bucket_is_private_and_readable_only_through_this_distribution" {
  command = apply

  assert {
    condition = alltrue([
      aws_s3_bucket_public_access_block.site.block_public_acls,
      aws_s3_bucket_public_access_block.site.block_public_policy,
      aws_s3_bucket_public_access_block.site.ignore_public_acls,
      aws_s3_bucket_public_access_block.site.restrict_public_buckets,
    ])
    error_message = "The bucket must block every form of public access."
  }
  assert {
    condition = alltrue([
      for statement in jsondecode(aws_s3_bucket_policy.site.policy).Statement : alltrue([
        statement.Principal == { Service = "cloudfront.amazonaws.com" },
        statement.Action == "s3:GetObject",
        statement.Condition.StringEquals["AWS:SourceArn"] == "arn:aws:cloudfront::111122223333:distribution/E1ABCDEF234567",
      ]) if statement.Effect == "Allow"
    ])
    error_message = "Only CloudFront, and only for this distribution, may read objects."
  }
  assert {
    condition     = length([for statement in jsondecode(aws_s3_bucket_policy.site.policy).Statement : statement if statement.Effect == "Allow"]) == 1
    error_message = "The policy must have exactly one Allow statement."
  }
  assert {
    condition = anytrue([
      for statement in jsondecode(aws_s3_bucket_policy.site.policy).Statement :
      statement.Effect == "Deny" && statement.Condition == { Bool = { "aws:SecureTransport" = "false" } }
    ])
    error_message = "Plain-HTTP requests to the bucket must be denied."
  }
}

run "cloudfront_signs_every_origin_request" {
  command = apply

  assert {
    condition = alltrue([
      aws_cloudfront_origin_access_control.site.signing_behavior == "always",
      aws_cloudfront_origin_access_control.site.signing_protocol == "sigv4",
      one(aws_cloudfront_distribution.site.origin).origin_access_control_id == aws_cloudfront_origin_access_control.site.id,
    ])
    error_message = "The distribution must reach the bucket through origin access control with SigV4 on every request."
  }
}

run "viewers_get_https_with_a_current_tls_policy" {
  command = apply

  assert {
    condition     = one(aws_cloudfront_distribution.site.default_cache_behavior).viewer_protocol_policy == "redirect-to-https"
    error_message = "HTTP requests must be redirected to HTTPS."
  }
  assert {
    condition = alltrue([
      one(aws_cloudfront_distribution.site.viewer_certificate).minimum_protocol_version == "TLSv1.2_2025",
      one(aws_cloudfront_distribution.site.viewer_certificate).ssl_support_method == "sni-only",
      one(aws_cloudfront_distribution.site.viewer_certificate).acm_certificate_arn == aws_acm_certificate_validation.site.certificate_arn,
    ])
    error_message = "Use the validated certificate, SNI, and the TLSv1.2_2025 security policy."
  }
  assert {
    condition = alltrue([
      aws_acm_certificate.site.region == "us-east-1",
      aws_acm_certificate.site.validation_method == "DNS",
      aws_acm_certificate.site.key_algorithm == "EC_prime256v1",
    ])
    error_message = "CloudFront certificates live in us-east-1 and renew automatically only with DNS validation."
  }
  assert {
    condition     = aws_route53_record.certificate_validation["www.example.com"].name == "_a79865eb4cd1a6ab990a45779b4e0b96.www.example.com."
    error_message = "The validation record must be published in the zone."
  }
}

run "security_headers_are_added_at_the_edge" {
  command = apply

  assert {
    condition = alltrue([
      one(one(aws_cloudfront_response_headers_policy.site.security_headers_config).strict_transport_security).access_control_max_age_sec >= 31536000,
      one(one(aws_cloudfront_response_headers_policy.site.security_headers_config).strict_transport_security).override,
      one(one(aws_cloudfront_response_headers_policy.site.security_headers_config).content_type_options).override,
      one(one(aws_cloudfront_response_headers_policy.site.security_headers_config).frame_options).frame_option == "DENY",
      one(one(aws_cloudfront_response_headers_policy.site.security_headers_config).referrer_policy).referrer_policy == "strict-origin-when-cross-origin",
    ])
    error_message = "HSTS for at least a year, nosniff, DENY framing, and a strict referrer policy are required."
  }
  assert {
    condition     = startswith(one(one(aws_cloudfront_response_headers_policy.site.security_headers_config).content_security_policy).content_security_policy, "default-src 'self'")
    error_message = "A Content-Security-Policy must be sent."
  }
  assert {
    condition     = one(aws_cloudfront_distribution.site.default_cache_behavior).response_headers_policy_id == aws_cloudfront_response_headers_policy.site.id
    error_message = "The distribution must apply the security headers policy."
  }
}

run "a_waf_with_managed_rules_and_a_rate_limit_guards_the_distribution" {
  command = apply

  assert {
    condition     = aws_wafv2_web_acl.site.scope == "CLOUDFRONT" && aws_wafv2_web_acl.site.region == "us-east-1"
    error_message = "A CloudFront web ACL must be global (scope CLOUDFRONT, in us-east-1)."
  }
  assert {
    condition = toset([
      for rule in aws_wafv2_web_acl.site.rule : one(one(rule.statement).managed_rule_group_statement).name
      if length(one(rule.statement).managed_rule_group_statement) > 0
    ]) == toset(["AWSManagedRulesAmazonIpReputationList", "AWSManagedRulesCommonRuleSet", "AWSManagedRulesKnownBadInputsRuleSet"])
    error_message = "The AWS managed baseline rule groups must be enabled."
  }
  assert {
    condition = anytrue([
      for rule in aws_wafv2_web_acl.site.rule :
      length(one(rule.statement).rate_based_statement) > 0
      ? one(one(rule.statement).rate_based_statement).limit == 2000 && length(one(rule.action).block) == 1
      : false
    ])
    error_message = "Clients above the rate limit must be blocked."
  }
  assert {
    condition     = aws_cloudfront_distribution.site.web_acl_id == aws_wafv2_web_acl.site.arn
    error_message = "The distribution must be attached to the web ACL."
  }
}

run "the_name_points_at_the_distribution_over_ipv4_and_ipv6" {
  command = apply

  assert {
    condition = alltrue([
      for type in ["A", "AAAA"] :
      one(aws_route53_record.site[type].alias).name == "d111111abcdef8.cloudfront.net"
    ])
    error_message = "A and AAAA aliases must point at the distribution."
  }
}

run "spend_is_watched" {
  command = apply

  assert {
    condition     = aws_budgets_budget.monthly.limit_amount == "20" && aws_budgets_budget.monthly.time_unit == "MONTHLY"
    error_message = "A monthly cost budget must exist."
  }
  assert {
    condition = toset([for n in aws_budgets_budget.monthly.notification : "${n.notification_type}:${n.threshold}"]) == toset([
      "ACTUAL:80", "FORECASTED:100",
    ])
    error_message = "Alert at 80% of actual spend and when the forecast exceeds the budget."
  }
}

run "rejects_unsafe_inline_scripts_in_the_csp" {
  command = plan

  variables {
    content_security_policy = "default-src 'self'; script-src 'self' 'unsafe-inline'"
  }

  expect_failures = [var.content_security_policy]
}

run "rejects_a_zero_budget" {
  command = plan

  variables {
    monthly_budget_usd = 0
  }

  expect_failures = [var.monthly_budget_usd]
}
