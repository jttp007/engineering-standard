---
id: networking.domains-and-dns
status: draft
owner: Network Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Domains and DNS

## Objective

Keep every domain the organization depends on registered, under its control, and answering correctly: protected against expiry, hijacking through the registrar, forged answers, unauthorized certificates, and takeover of forgotten subdomains.

## Scope

Covers registering and protecting domains, running public authoritative DNS (records, TTLs, changes, monitoring), DNSSEC, CAA, and dangling records. Mail records (SPF, DKIM, DMARC, MTA-STS) are in [email domain authentication](email-domain-authentication.md). Certificates are in [TLS and certificates](tls-and-certificates.md). Internal resolution and DNS fundamentals are in the [network baseline](network-baseline.md). Hosting, CDN, and edge services are planned for the next Phase 8 batch (see [PROGRESS.md](../PROGRESS.md#planned-scope)). This is engineering guidance, not legal advice on domain disputes or trademarks.

## Current context (checked 2026-12-07)

- **RDAP has replaced WHOIS.** Since 2025-01-28 ICANN treats the Registration Data Access Protocol as the definitive source of registration data for generic top-level domains; registrars and registries no longer have to run WHOIS on port 43. Monitoring and tooling that parse WHOIS output must move to RDAP.
- **Transfer rules are changing.** On 2026-06-07 the ICANN Board adopted all 47 recommendations of the Transfer Policy Review, including mandatory security locks, clearer rules on when a transfer may be denied, and notices to the registrant. Implementation dates are not yet set. Separately, registrars have moved transfer approval from the administrative contact to the registrant (for example Realtime Register on 2026-08-04); check your registrar's current procedure.
- **DNSSEC algorithm guidance now lives in the IANA registry.** RFC 9904 (November 2025) replaced RFC 8624 and moved the recommendations into the IANA DNSSEC algorithm registries. RFC 9905 prohibits signing with the SHA-1 algorithms RSASHA1 (5) and RSASHA1-NSEC3-SHA1 (7). ECDSA P-256 (13), RSASHA256 (8), and Ed25519 (15) are recommended for signing; DS records must use SHA-256, not SHA-1. The [DNS example](../examples/dns/README.md) found that dnspython 2.9's default policy still signs with RSASHA1.
- **Certificate authorities now validate DNSSEC.** CA/Browser Forum ballot SC-085v2 requires CAs to validate DNSSEC, where it is present, for CAA and domain-control lookups from 2026-03-15. A broken DNSSEC chain now also blocks certificate issuance and renewal.
- **CAA account binding becomes mandatory for CAs.** Ballot SC-098v2 requires CAs to process the RFC 8657 `accounturi` and `validationmethods` parameters from 2027-03-15. With them a CAA record can allow one ACME account and one validation method, not just one CA.
- **Panama (.pa).** The ccTLD is run by NIC-Panamá at the Universidad Tecnológica de Panamá, with second-level categories such as `com.pa`, `org.pa`, and `gob.pa` and its own registration rules (for example a reserved-names list, and `gob.pa` sites hosted in Panama). The IANA root zone database lists `.pa` as an insecure delegation: the TLD is not DNSSEC-signed, so a `.pa` name cannot get a validated chain of trust today. Registrar lock, monitoring, CAA, and the other controls on this page still apply. Check NIC-Panamá's current rules before registering.

## Engineering principles

- **A domain is production infrastructure.** Whoever controls the registrar account controls the website, the mail, and every certificate for the name. Protect the registrar account like the cloud root account.
- **DNS answers are cached; changes are not instant.** Every change takes up to the old TTL to reach everyone, and "no such name" answers are cached too. Plan changes around TTLs instead of hoping they propagate.
- **Records outlive the resources they point to.** A record for a deleted bucket, app, or IP address keeps pointing at whoever claims that resource next. Records must be removed with the resource, not afterwards.
- **Fail closed, but know how.** DNSSEC turns forged answers into failures, and also turns operational mistakes (expired signatures, a wrong DS) into outages. Adopt it with automation and monitoring, or not at all.

## Requirements

1. **Ownership.** Every domain is registered to the organization (not to an employee or agency), listed in an inventory with an owner, purpose, registrar, expiry date, and DNS provider, and paid for by an account that survives staff changes.
2. **Registrar account security.** Single sign-on or phishing-resistant MFA, a small named group of administrators, no shared logins, and alerts on contact, name-server, and lock changes. API keys for DNS automation are scoped to the zones they manage.
3. **Lock and renewal.** Auto-renew on, registrar transfer lock (`clientTransferProhibited`) on, and a registry lock (`server*Prohibited`, changed only through an out-of-band procedure) for the domains whose loss would stop the business. Expiry is monitored independently of the registrar's reminders, at least 60 days ahead.
4. **DNS as code.** Zones are defined in version control and changed through review and a pipeline, with the previous state recoverable. Console edits are emergencies and are reconciled afterwards.
5. **Planned changes.** Before moving a record, lower its TTL and wait at least the old TTL; keep the old target serving until the old TTL has passed after the change. Use 300 seconds or less for records you may need to move quickly, and longer TTLs for stable records.
6. **DNSSEC where the parent is signed.** Sign the zone with algorithm 13 (or 15, or 8), publish a SHA-256 DS at the parent, automate re-signing, monitor signature expiry and the DS-to-DNSKEY match from outside, and run key rollovers with both keys published until the parent's DS has changed.
7. **CAA on every domain.** Allow only the CAs you use, with `accounturi` and `validationmethods` where your CA supports them, forbid wildcards (`issuewild ";"`) unless needed, and set `iodef` to a monitored address.
8. **No dangling records.** Delete DNS records in the same change that deletes the resource they point to, and compare the zone with the inventory of cloud and hosting resources on a schedule.
9. **Unused and parked domains.** Domains that host nothing still publish CAA, and those that send no mail publish a null MX, SPF `-all`, and DMARC `reject` (see [email domain authentication](email-domain-authentication.md)).

## Recommended practices

- Choose a registrar that supports transfer lock, registry lock for your TLDs, DNSSEC with DS management (preferably through an API or CDS/CDNSKEY automation, RFC 7344 and RFC 9615), MFA or single sign-on, and audit logs. Check TLD support before committing: many registrars do not offer every ccTLD.
- Register the obvious variants and the brand in the ccTLDs of the markets you serve, and point them at the main site with redirects rather than duplicate content.
- Run authoritative DNS on a provider with an anycast network and an SLA. For the most critical domains, consider two providers (multi-signer DNSSEC is described in RFC 8901) and test that both serve the same zone.
- Prefer NSEC3 with zero extra iterations and no salt (RFC 9276) if you want to make zone walking harder; NSEC is simpler and lets anyone list every name, which the example demonstrates. Do not rely on either to keep names secret.
- Keep SOA timers sensible: a negative-caching value (the SOA MINIMUM) of 300 to 3,600 seconds, so a newly created name becomes visible soon after a failed lookup.
- Monitor from outside: resolution of key names from several networks, DNSSEC validation (for example with a validating resolver or DNSViz), the DS at the parent, CAA, expiry dates through RDAP, and name-server changes.
- Use certificate transparency monitoring for your domains to catch unexpected issuance.

## Implementation examples

The Route 53 module in [`examples/infrastructure/terraform-dns`](../examples/infrastructure/terraform-dns/main.tf) locks the registration, signs the zone, and limits certificate issuance. Its key policy lets Route 53 sign only for this hosted zone in this account:

```hcl
resource "aws_route53domains_registered_domain" "this" {
  domain_name        = var.domain_name
  auto_renew         = true
  transfer_lock      = true
  registrant_privacy = true # also admin, billing, and tech
  dynamic "name_server" {
    for_each = aws_route53_zone.this.name_servers
    content { name = name_server.value }
  }
}

resource "aws_kms_key" "dnssec" {
  region                   = "us-east-1"    # required by Route 53 DNSSEC
  customer_master_key_spec = "ECC_NIST_P256" # algorithm 13
  key_usage                = "SIGN_VERIFY"
  # policy: dnssec-route53.amazonaws.com may DescribeKey, GetPublicKey, and Sign only with
  # aws:SourceAccount = this account and aws:SourceArn = this hosted zone.
}

resource "aws_route53_record" "caa" {
  zone_id = aws_route53_zone.this.zone_id
  name    = var.domain_name
  type    = "CAA"
  ttl     = 3600
  records = [
    "0 issue \"letsencrypt.org; accounturi=${var.acme_account_uri}; validationmethods=dns-01\"",
    "0 issuewild \";\"",
    "0 iodef \"${var.incident_mailbox}\"",
  ]
}
```

Eleven `terraform test` runs check it against a mocked AWS provider: the lock, renewal, and privacy settings; delegation to the zone's name servers; the key's region, spec, and usage; the key policy conditions; the DS record sent to the registrar; the CAA records; mail records for a domain that sends nothing; and rejected inputs. Eight mutations each failed a run.

What the offline [DNS example](../examples/dns/README.md) showed:

| Situation | Result |
| --- | --- |
| Answer changed after signing | Bogus: validation fails. |
| Signatures past their expiration | Every answer from the zone fails validation. |
| New key-signing key published without the old one while the parent still has the old DS | Validation fails: "no DNSKEY matches the parent's DS record". |
| Both keys published during the rollover | Validates with the old DS, both, or the new DS. |
| DS with SHA-1, signing with RSASHA1 | Refused by the example's policy; dnspython's default still signs with RSASHA1. |
| Following the NSEC chain | Lists every name in the zone. |
| `issuewild ";"` with Let's Encrypt allowed | Wildcard refused, even for the allowed CA and account. |
| CAA at `internal.example.com` | Replaces the parent's records for that name; there is no merging. |
| CNAME to a provider | The provider's CAA records decide which CA may issue. |
| Zone compared with the resource inventory | Found a CNAME to an unclaimed hosting name, one to a deleted bucket, a released cloud address, a delegation to a deleted hosted zone, and a CNAME to a removed name. |

## Anti-patterns

- Domains registered on a personal account or credit card, or by an agency that keeps the login.
- Expiry tracked only through the registrar's emails to one person.
- Changing a record with a one-day TTL and expecting it to take effect within minutes.
- Turning on DNSSEC by hand and never monitoring signature expiry or the DS; removing DNSSEC by deleting the zone's keys before the parent's DS.
- Deleting a cloud resource and leaving its CNAME or A record "for later".
- Delegating a subdomain to a provider's name servers and then deleting the hosted zone there.
- A CAA record that allows every CA someone has ever used, or no CAA at all.
- Long-lived registrar or DNS API keys with access to every zone, stored in CI variables without rotation.

## Security considerations

Registrar and DNS-provider accounts are among the most valuable targets an attacker can take: with them they can redirect traffic, receive mail, and obtain certificates. Treat changes to name servers, DS records, and locks as high-risk changes that need review and generate alerts. Subdomain takeover lets an attacker serve content, steal cookies scoped to the parent domain, and pass domain validation for certificates. DNSSEC protects answers, not the registrar account. Record the registrar, DNS provider, and certificate authorities as dependencies in the [threat model](../06-security/threat-modeling.md).

## Performance considerations

Lookup latency adds to every first connection. Anycast authoritative providers answer close to the resolver; resolvers cache answers for the TTL, so very short TTLs (under 60 seconds) increase lookup traffic and latency for little benefit. DNSSEC adds response size (signatures and keys); ECDSA P-256 keeps it smaller than RSA. Avoid long CNAME chains, which cost a lookup each.

## Testing requirements

- Zone files or DNS-as-code changes are checked before deployment: syntax, record conflicts, CAA present, no dangling targets against the current inventory.
- DNSSEC behaviour is tested before production: validation succeeds, tampered and expired data fails, and a rollover keeps validation working at every step (the [DNS example](../examples/dns/README.md) shows how).
- Infrastructure code for registration and DNS has tests for the lock, renewal, DNSSEC, and CAA settings (as in the Terraform module).
- After deployment, external monitoring confirms resolution, validation, DS, CAA, and expiry on a schedule, with alerts to an owner.

## AI agent instructions

Never change name servers, DS records, registrar locks, or delete DNS records without the domain owner's explicit approval; these changes can take a domain offline for longer than the TTL. Before suggesting a record change, state the current TTL and how long the change takes to reach everyone. When removing a resource, list the DNS records that point to it. Do not suggest disabling DNSSEC validation to fix a resolution error; find the broken signature or DS. Do not register, transfer, or renew domains on the user's behalf.

## Verification checklist

- [ ] Inventory of domains with owner, registrar, DNS provider, and expiry; registered to the organization.
- [ ] Registrar account with SSO or phishing-resistant MFA, few administrators, and change alerts.
- [ ] Auto-renew and transfer lock on; registry lock for critical domains; independent expiry monitoring.
- [ ] Zones in version control, changed through review; TTLs planned for changes.
- [ ] DNSSEC signed with algorithm 13, 15, or 8 and a SHA-256 DS where the parent is signed; expiry and DS monitored; rollover procedure tested.
- [ ] CAA with the CAs in use, `accounturi` and `validationmethods` where supported, `issuewild` restricted, `iodef` monitored.
- [ ] No dangling CNAME, address, or NS records; scheduled comparison with the resource inventory.
- [ ] Parked and non-mail domains publish CAA, null MX, SPF `-all`, and DMARC `reject`.

## References

- [ICANN: launching RDAP, sunsetting WHOIS](https://www.icann.org/en/announcements/details/icann-update-launching-rdap-sunsetting-whois-27-01-2025-en) (January 2025)
- [ICANN Board resolutions of 2026-06-07 (Transfer Policy Review)](https://www.icann.org/en/board-activities-and-meetings/materials/preliminary-report-regular-meeting-of-the-icann-board-07-06-2026-en)
- [Realtime Register: ICANN updates gTLD transfer policy from 4 August 2026](https://realtimeregister.com/blogs/icann-updates-gtld-transfer-policy-from-4-august-2026) (a registrar's notice)
- [RFC 9364: DNS Security Extensions (BCP 237)](https://www.rfc-editor.org/rfc/rfc9364)
- [RFC 9904: DNSSEC Cryptographic Algorithm Recommendation Update Process](https://www.rfc-editor.org/rfc/rfc9904) and [RFC 9905: Deprecating the Use of SHA-1 in DNSSEC Signature Algorithms](https://www.rfc-editor.org/rfc/rfc9905) (November 2025)
- [RFC 9276: Guidance for NSEC3 Parameter Settings](https://www.rfc-editor.org/rfc/rfc9276); [RFC 7344](https://www.rfc-editor.org/rfc/rfc7344) and [RFC 9615](https://www.rfc-editor.org/rfc/rfc9615) (DS automation); [RFC 8901: Multi-Signer DNSSEC Models](https://www.rfc-editor.org/rfc/rfc8901)
- [RFC 2308: Negative Caching of DNS Queries](https://www.rfc-editor.org/rfc/rfc2308)
- [RFC 8659: DNS Certification Authority Authorization (CAA)](https://www.rfc-editor.org/rfc/rfc8659) and [RFC 8657: CAA Record Extensions for Account URI and ACME Method Binding](https://www.rfc-editor.org/rfc/rfc8657)
- CA/Browser Forum ballots [SC-085v2 (DNSSEC validation for CAA and DCV)](https://cabforum.org/2025/06/18/ballot-sc-085v2-require-validation-of-dnssec-when-present-for-caa-and-dcv-lookups/) and [SC-098v2 (process RFC 8657 parameters)](https://cabforum.org/2026/05/13/ballot-sc098v2-process-rfc-8657-caa-parameters/)
- [IANA root zone database: .pa](https://www.iana.org/domains/root/db/pa.html) and [NIC-Panamá](https://nic.pa)
- Amazon Route 53: [customer managed keys for DNSSEC](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/dns-configuring-dnssec-cmk-requirements.html), [key permissions](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/access-control-managing-permissions.html), [domain transfer lock](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/domain-lock.html)

## Last reviewed

2026-12-07. Sources checked on that date. Review again when the ICANN transfer-policy changes take effect, on 2027-03-15 when CAA parameter processing becomes mandatory, and whenever the DNS or registrar provider changes.
