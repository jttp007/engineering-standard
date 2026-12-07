# Runs entirely offline: the AWS provider is mocked, so no credentials, account, or domain are needed.
mock_provider "aws" {
  mock_data "aws_caller_identity" {
    defaults = { account_id = "111122223333" }
  }
  mock_resource "aws_route53_zone" {
    defaults = {
      zone_id      = "Z0123456789ABCDEFGHIJ"
      name_servers = ["ns-1.awsdns-01.org", "ns-2.awsdns-02.co.uk", "ns-3.awsdns-03.com", "ns-4.awsdns-04.net"]
    }
  }
  mock_resource "aws_kms_key" {
    defaults = { arn = "arn:aws:kms:us-east-1:111122223333:key/11111111-1111-1111-1111-111111111111" }
  }
  mock_resource "aws_route53_key_signing_key" {
    defaults = {
      flag                   = 257
      signing_algorithm_type = 13
      public_key             = "dGVzdC1rZXk="
      ds_record              = "12345 13 2 0123456789ABCDEF0123456789ABCDEF0123456789ABCDEF0123456789ABCDEF"
    }
  }
}

variables {
  domain_name      = "example.com"
  acme_account_uri = "https://acme-v02.api.letsencrypt.org/acme/acct/123456"
  incident_mailbox = "mailto:security@example.org"
  tags             = { owner = "platform" }
}

run "registration_is_locked_renews_and_hides_contacts" {
  command = apply

  assert {
    condition     = aws_route53domains_registered_domain.this[0].transfer_lock && aws_route53domains_registered_domain.this[0].auto_renew
    error_message = "The domain must be locked against transfer and renew automatically."
  }
  assert {
    condition = alltrue([
      aws_route53domains_registered_domain.this[0].admin_privacy,
      aws_route53domains_registered_domain.this[0].billing_privacy,
      aws_route53domains_registered_domain.this[0].registrant_privacy,
      aws_route53domains_registered_domain.this[0].tech_privacy,
    ])
    error_message = "Contact details must be hidden from public registration data."
  }
  assert {
    condition     = toset([for ns in aws_route53domains_registered_domain.this[0].name_server : ns.name]) == toset(aws_route53_zone.this.name_servers)
    error_message = "The registrar must delegate to this zone's name servers."
  }
}

run "dnssec_signs_with_an_ecc_key_in_us_east_1" {
  command = apply

  assert {
    condition = alltrue([
      aws_kms_key.dnssec.region == "us-east-1",
      aws_kms_key.dnssec.customer_master_key_spec == "ECC_NIST_P256",
      aws_kms_key.dnssec.key_usage == "SIGN_VERIFY",
    ])
    error_message = "Route 53 DNSSEC needs an ECC_NIST_P256 signing key in us-east-1."
  }
  assert {
    condition     = aws_route53_key_signing_key.this.status == "ACTIVE" && aws_route53_hosted_zone_dnssec.this.signing_status == "SIGNING"
    error_message = "The key-signing key must be active and the zone signed."
  }
}

run "only_route53_for_this_zone_may_use_the_key" {
  command = apply

  assert {
    condition = alltrue([
      for statement in jsondecode(aws_kms_key.dnssec.policy).Statement : alltrue([
        statement.Principal == { Service = "dnssec-route53.amazonaws.com" },
        statement.Condition.ArnEquals["aws:SourceArn"] == "arn:aws:route53:::hostedzone/Z0123456789ABCDEFGHIJ",
        statement.Condition.StringEquals["aws:SourceAccount"] == "111122223333",
      ]) if statement.Sid == "Route53DnssecForThisZoneOnly"
    ])
    error_message = "Route 53 may sign only for this hosted zone in this account (confused-deputy protection)."
  }
  assert {
    condition = alltrue([
      for statement in jsondecode(aws_kms_key.dnssec.policy).Statement :
      statement.Condition.Bool["kms:GrantIsForAWSResource"] == true if statement.Sid == "Route53DnssecGrants"
    ])
    error_message = "Grants must be limited to AWS resources."
  }
  assert {
    condition     = length([for statement in jsondecode(aws_kms_key.dnssec.policy).Statement : statement if can(statement.Principal.Service)]) == 2
    error_message = "Only the two Route 53 DNSSEC statements may name a service principal."
  }
}

run "the_registrar_publishes_the_ds_record" {
  command = apply

  assert {
    condition = alltrue([
      one(aws_route53domains_delegation_signer_record.this[0].signing_attributes).algorithm == 13,
      one(aws_route53domains_delegation_signer_record.this[0].signing_attributes).flags == 257,
      one(aws_route53domains_delegation_signer_record.this[0].signing_attributes).public_key == aws_route53_key_signing_key.this.public_key,
    ])
    error_message = "The parent zone must receive the active key-signing key."
  }
}

run "caa_allows_one_acme_account_and_no_wildcards" {
  command = apply

  assert {
    condition = toset(aws_route53_record.caa.records) == toset([
      "0 issue \"letsencrypt.org; accounturi=https://acme-v02.api.letsencrypt.org/acme/acct/123456; validationmethods=dns-01\"",
      "0 issuewild \";\"",
      "0 iodef \"mailto:security@example.org\"",
    ])
    error_message = "CAA must name one ACME account and DNS validation, forbid wildcards, and report violations."
  }
}

run "a_domain_without_mail_rejects_spoofed_mail" {
  command = apply

  variables {
    dmarc_policy = "none" # ignored: a domain that sends nothing has no reason to monitor first
  }

  assert {
    condition     = one(aws_route53_record.null_mx[0].records) == "0 ." && one(aws_route53_record.spf_none[0].records) == "v=spf1 -all"
    error_message = "A domain that sends no mail needs a null MX and SPF -all."
  }
  assert {
    condition     = startswith(one(aws_route53_record.dmarc.records), "v=DMARC1; p=reject; sp=reject; np=reject;")
    error_message = "A domain that sends no mail needs DMARC reject for itself and every subdomain."
  }
}

run "a_mail_domain_keeps_its_own_mail_records" {
  command = apply

  variables {
    sends_mail   = true
    dmarc_policy = "quarantine"
  }

  assert {
    condition     = length(aws_route53_record.null_mx) == 0 && length(aws_route53_record.spf_none) == 0
    error_message = "A domain that sends mail must not get a null MX or SPF -all."
  }
  assert {
    condition     = startswith(one(aws_route53_record.dmarc.records), "v=DMARC1; p=quarantine; sp=quarantine; np=reject;")
    error_message = "The chosen DMARC policy applies; non-existent subdomains are still rejected."
  }
}

run "another_registrar_gets_the_ds_record_by_hand" {
  command = apply

  variables {
    domain_name         = "example.com.pa"
    manage_registration = false
  }

  assert {
    condition     = length(aws_route53domains_registered_domain.this) == 0 && length(aws_route53domains_delegation_signer_record.this) == 0
    error_message = "No Route 53 Domains resources when another registrar holds the domain."
  }
  assert {
    condition     = output.ds_record == aws_route53_key_signing_key.this.ds_record
    error_message = "The DS record must be available to enter at the other registrar."
  }
}

run "rejects_a_domain_name_with_upper_case" {
  command = plan

  variables {
    domain_name = "Example.com"
  }

  expect_failures = [var.domain_name]
}

run "rejects_a_domain_name_with_a_trailing_dot" {
  command = plan

  variables {
    domain_name = "example.com."
  }

  expect_failures = [var.domain_name]
}

run "rejects_an_acme_account_from_another_ca" {
  command = plan

  variables {
    acme_account_uri = "https://acme.example.net/acct/1"
  }

  expect_failures = [var.acme_account_uri]
}
