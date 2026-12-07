# A public domain that is hard to hijack: registrar lock and auto-renew, a DNSSEC-signed
# Route 53 zone with its DS record at the registrar, CAA limited to one ACME account, and,
# for a domain that sends no mail, records that make spoofing it fail everywhere.

data "aws_caller_identity" "current" {}

locals {
  zone_arn = "arn:aws:route53:::hostedzone/${aws_route53_zone.this.zone_id}"
  caa = concat(
    ["0 issue \"letsencrypt.org; accounturi=${var.acme_account_uri}; validationmethods=dns-01\""],
    [for issuer in var.additional_caa_issuers : "0 issue \"${issuer}\""],
    ["0 issuewild \";\"", "0 iodef \"${var.incident_mailbox}\""],
  )
  # A domain that sends nothing also has no subdomains that send; np covers names that do not exist.
  dmarc_policy = var.sends_mail ? var.dmarc_policy : "reject"
  dmarc        = "v=DMARC1; p=${local.dmarc_policy}; sp=${local.dmarc_policy}; np=reject; rua=${var.incident_mailbox}"
}

resource "aws_route53_zone" "this" {
  name    = var.domain_name
  comment = "Public zone for ${var.domain_name}, managed by Terraform"
  # Never delete a zone that still holds records as a side effect of a plan.
  force_destroy = false
  tags          = var.tags
}

# --- Registration -------------------------------------------------------------------------

resource "aws_route53domains_registered_domain" "this" {
  count = var.manage_registration ? 1 : 0

  domain_name   = var.domain_name
  auto_renew    = true
  transfer_lock = true
  # Hide contact details from public registration data (RDAP).
  admin_privacy      = true
  billing_privacy    = true
  registrant_privacy = true
  tech_privacy       = true

  dynamic "name_server" {
    for_each = aws_route53_zone.this.name_servers
    content {
      name = name_server.value
    }
  }

  tags = var.tags
}

# --- DNSSEC -------------------------------------------------------------------------------

# Route 53 signs with an asymmetric ECC_NIST_P256 KMS key, which must live in us-east-1.
resource "aws_kms_key" "dnssec" {
  region                   = "us-east-1"
  description              = "DNSSEC key-signing key for ${var.domain_name}"
  customer_master_key_spec = "ECC_NIST_P256"
  key_usage                = "SIGN_VERIFY"
  deletion_window_in_days  = 30
  tags                     = var.tags

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "AccountAdministration"
        Effect    = "Allow"
        Principal = { AWS = "arn:aws:iam::${data.aws_caller_identity.current.account_id}:root" }
        Action    = "kms:*"
        Resource  = "*"
      },
      {
        Sid       = "Route53DnssecForThisZoneOnly"
        Effect    = "Allow"
        Principal = { Service = "dnssec-route53.amazonaws.com" }
        Action    = ["kms:DescribeKey", "kms:GetPublicKey", "kms:Sign"]
        Resource  = "*"
        Condition = {
          StringEquals = { "aws:SourceAccount" = data.aws_caller_identity.current.account_id }
          ArnEquals    = { "aws:SourceArn" = local.zone_arn }
        }
      },
      {
        Sid       = "Route53DnssecGrants"
        Effect    = "Allow"
        Principal = { Service = "dnssec-route53.amazonaws.com" }
        Action    = "kms:CreateGrant"
        Resource  = "*"
        Condition = { Bool = { "kms:GrantIsForAWSResource" = true } }
      },
    ]
  })
}

resource "aws_route53_key_signing_key" "this" {
  hosted_zone_id             = aws_route53_zone.this.zone_id
  key_management_service_arn = aws_kms_key.dnssec.arn
  name                       = "ksk1"
  status                     = "ACTIVE"
}

resource "aws_route53_hosted_zone_dnssec" "this" {
  hosted_zone_id = aws_route53_key_signing_key.this.hosted_zone_id
  signing_status = "SIGNING"
}

# The parent zone only trusts the signatures once it publishes this DS record.
resource "aws_route53domains_delegation_signer_record" "this" {
  count = var.manage_registration ? 1 : 0

  domain_name = var.domain_name
  signing_attributes {
    algorithm  = aws_route53_key_signing_key.this.signing_algorithm_type
    flags      = aws_route53_key_signing_key.this.flag
    public_key = aws_route53_key_signing_key.this.public_key
  }

  depends_on = [aws_route53_hosted_zone_dnssec.this]
}

# --- Certificates and mail ----------------------------------------------------------------

resource "aws_route53_record" "caa" {
  zone_id = aws_route53_zone.this.zone_id
  name    = var.domain_name
  type    = "CAA"
  ttl     = 3600
  records = local.caa
}

resource "aws_route53_record" "dmarc" {
  zone_id = aws_route53_zone.this.zone_id
  name    = "_dmarc.${var.domain_name}"
  type    = "TXT"
  ttl     = 3600
  records = [local.dmarc]
}

resource "aws_route53_record" "null_mx" {
  count = var.sends_mail ? 0 : 1

  zone_id = aws_route53_zone.this.zone_id
  name    = var.domain_name
  type    = "MX"
  ttl     = 3600
  records = ["0 ."] # RFC 7505: this domain accepts no mail
}

resource "aws_route53_record" "spf_none" {
  count = var.sends_mail ? 0 : 1

  zone_id = aws_route53_zone.this.zone_id
  name    = var.domain_name
  type    = "TXT"
  ttl     = 3600
  records = ["v=spf1 -all"]
}
