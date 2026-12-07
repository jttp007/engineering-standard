---
id: networking.email-domain-authentication
status: draft
owner: Network Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Email domain authentication

## Objective

Make mail from the organization's domains verifiably its own, so it is delivered, and make mail forged in its name fail, so it is rejected, for every domain, including those that never send mail.

## Scope

Covers SPF, DKIM, DMARC, mailbox-provider sender requirements, transport security for receiving mail (MTA-STS, TLS reporting, DANE), and domains that send no mail. Registration, DNS operations, DNSSEC, and CAA are in [domains and DNS](domains-and-dns.md). Application code that sends mail through a provider follows [secrets management](../06-security/secrets-management.md) for its credentials. Content, consent, and marketing law are out of scope.

## Current context (checked 2026-12-07)

- **DMARC is now a Standards Track protocol.** RFC 9989 (core), RFC 9990 (aggregate reports), and RFC 9991 (failure reports) were published on 2026-05-20, replacing RFC 7489 and RFC 9091. The Public Suffix List is replaced by a DNS tree walk with a `psd` tag; `pct`, `rf`, and `ri` are deprecated; `np` sets the policy for subdomains that do not exist; SPF alignment uses only the MAIL FROM identity. The [DNS example](../examples/dns/README.md) implements and tests the tree walk.
- **Mailbox providers require authentication.** Gmail requires every sender to use SPF or DKIM, valid forward and reverse DNS, and TLS, and to keep reported spam below 0.3%. Senders of more than 5,000 messages a day to personal Gmail accounts need SPF and DKIM, a DMARC record (`p=none` is enough), alignment of the From domain with SPF or DKIM, and one-click unsubscribe (RFC 8058) for marketing mail. Yahoo has equivalent rules. Outlook.com rejects mail from domains sending 5,000 or more messages to its consumer services that do not pass SPF, DKIM, and DMARC, with `550 5.7.515`.
- **DKIM keys.** RFC 8301 forbids `rsa-sha1` and keys below 1,024 bits; Gmail recommends 2,048-bit RSA. Ed25519 keys (RFC 8463) are much shorter, but not every receiver verifies them, so they are added alongside RSA, not instead of it.

## Engineering principles

- **Authentication proves who sent; DMARC decides what happens to forgeries.** SPF and DKIM alone let anyone put your domain in the visible From address. Only DMARC ties the visible domain to an authenticated one and asks receivers to reject failures.
- **Every service that sends as you must be enrolled.** A forgotten newsletter tool or ticketing system that sends as your domain fails DMARC the day you enforce it. Inventory senders before raising the policy.
- **Domains that never send mail are the easiest to forge and the easiest to protect.** Say explicitly that they send nothing.
- **DNS limits are real limits.** SPF allows ten lookups; past that, receivers return a permanent error and the record protects nothing for the senders listed after the limit.

## Requirements

1. **Inventory senders.** List every system that sends mail with each domain in From (mail platform, marketing, CRM, ticketing, application mailers, monitoring), with its envelope (MAIL FROM) domain and DKIM signing domain.
2. **SPF.** One SPF record per sending name, within ten DNS-querying terms when fully expanded, ending in `-all` (or `~all` while enrolling senders), without `+all`, `?all`, or `ptr`. Use a subdomain as the envelope domain for each bulk provider (for example `bounces.example.com`) so its include does not count against the main record.
3. **DKIM.** Every sending system signs with your domain (`d=` aligned with From) using RSA 2,048-bit keys and `rsa-sha256`; keys are rotated at least yearly and when a provider or employee with access leaves, by publishing a new selector, switching, and revoking the old one with an empty `p=` after mail in transit has been delivered.
4. **DMARC.** Every domain publishes `_dmarc` with an aggregate-report address (`rua`) that someone reads. Sending domains move from `p=none` to `quarantine` to `reject` once reports show every legitimate sender aligned; the organizational domain sets `sp` and `np` (`np=reject`). Reports sent to another domain require that domain to authorize them (a `<domain>._report._dmarc` record).
5. **Non-sending domains.** Publish a null MX (`0 .`, RFC 7505), `v=spf1 -all`, and DMARC `p=reject` with `sp=reject` and `np=reject`.
6. **Provider requirements.** Bulk senders meet the current Gmail, Yahoo, and Outlook.com rules: SPF and DKIM, DMARC, alignment, valid reverse DNS, TLS, one-click unsubscribe for marketing mail, and spam rates monitored in the providers' tools.
7. **Receiving securely.** Domains that receive mail publish MTA-STS (RFC 8461) in `enforce` mode after a `testing` period, and TLS reporting (RFC 8460); domains with DNSSEC may add DANE for SMTP (RFC 7672).
8. **Monitoring.** DMARC aggregate reports are processed (by a tool or service) and reviewed; new failing sources and drops in alignment raise alerts; DNS changes to SPF, DKIM, and DMARC records go through review like other DNS changes.

## Recommended practices

- Roll out DMARC in stages: `p=none` with reports for two to four weeks; fix or enrol every legitimate source; then `quarantine`, then `reject`. RFC 9989 deprecates `pct`, so stage by subdomain or by time rather than by percentage.
- Use subdomains to separate mail streams (`news.example.com` for marketing, `example.com` for people, `notify.example.com` for applications), so a reputation or authentication problem in one does not affect the others.
- Prefer DKIM alignment over SPF alignment: DKIM survives forwarding, SPF usually does not. Mailing lists and forwarders that change messages break both; ARC (RFC 8617) can help receivers, but you cannot rely on it.
- Flatten SPF only with automation that updates the record when providers change their addresses; a hand-flattened record goes stale silently.
- Keep DKIM private keys in the sending platform or a secrets manager, never in repositories; publish public keys through DNS as code.
- Protect lookalike and defensive domains you register with the non-sending records as soon as they are registered.

## Implementation examples

Records for an organization that sends from its own servers, an office range, and an email service provider, from the [DNS example](../examples/dns/README.md) zone:

```dns
example.com.          TXT  "v=spf1 mx ip4:198.51.100.0/24 include:_spf.esp.example.net -all"
bounces.example.com.  TXT  "v=spf1 include:_spf.esp.example.net -all"
_dmarc.example.com.   TXT  "v=DMARC1; p=reject; sp=quarantine; np=reject; rua=mailto:dmarc-reports@example.com"
```

A domain that never sends mail (the Terraform module in [`examples/infrastructure/terraform-dns`](../examples/infrastructure/terraform-dns/main.tf) publishes these when `sends_mail` is false):

```dns
example.org.          MX   0 .
example.org.          TXT  "v=spf1 -all"
_dmarc.example.org.   TXT  "v=DMARC1; p=reject; sp=reject; np=reject; rua=mailto:dmarc@example.com"
```

What the tests showed:

| Situation | Result |
| --- | --- |
| SPF that grew to 18 lookups through six providers | Passes a sender matched in the first include; `permerror` after 11 lookups for a sender listed in the sixth. |
| Three SPF lookups that return nothing | `permerror` (the void-lookup limit is two). |
| Two SPF records on one name | `permerror` for every sender. |
| Mail from `billing-update.example.com`, a name that does not exist | DMARC `np=reject` applies. |
| An existing subdomain without its own record | The organizational domain's `sp` applies (`quarantine`). |
| DKIM signed by the provider's own domain | Does not align with the From domain: DMARC fails. |
| DKIM signed by `mail.example.com` for From `example.com` | Aligns under relaxed alignment; fails under `adkim=s`. |
| Body or subject changed after DKIM signing | Verification fails. |
| Selector revoked with an empty `p=` | Every signature with that selector fails. |
| Invalid DMARC policy (`p=block`) | Treated as `p=none` if `rua` is present; otherwise DMARC is not applied at all. |
| Two DMARC records at one name | Both are discarded. |

## Anti-patterns

- `p=none` left in place for years, with nobody reading the reports.
- SPF records that end in `+all` or `?all`, or that pile up includes for providers no longer used.
- Letting a provider sign with its own domain instead of yours, so DKIM never aligns.
- Publishing a second SPF or DMARC record instead of editing the existing one.
- 1,024-bit DKIM keys that were never rotated; private keys copied into tickets or repositories.
- Parked and defensive domains with no mail records at all, which anyone can use as a From domain.
- Sending application mail from the main domain without the platform being enrolled, then blaming the receiver for rejecting it.

## Security considerations

Mail spoofing of the organization's own domains drives phishing of customers and staff, invoice fraud, and password-reset abuse. DMARC at `reject` stops exact-domain spoofing at receivers that enforce it; it does not stop lookalike domains, display-name spoofing, or compromised accounts, which need user training, lookalike monitoring, and account security. DMARC failure reports can contain personal data; RFC 9991 adds privacy guidance for them, and any you receive must be treated as sensitive. Third-party senders hold signing keys for your domain: include them in vendor reviews and revoke their selectors when contracts end.

## Performance considerations

Every SPF include costs receivers a lookup and adds delay; keep records short and avoid deep nesting. RSA 2,048-bit DKIM public keys exceed 255 bytes and are published as several TXT strings, which DNS-as-code tools must split correctly; DNS responses above about 1,232 bytes may fall back to TCP. Ed25519 keys fit in one string.

## Testing requirements

- Validate SPF, DKIM, and DMARC records before publishing them: syntax, single record per name, fully expanded SPF lookup count, key size, and the policy that applies to subdomains (as the [DNS example](../examples/dns/README.md) does offline).
- Send a test message from each enrolled system to a mailbox that shows authentication results, and confirm SPF, DKIM, and DMARC pass with alignment.
- Review aggregate reports for at least two weeks before raising the DMARC policy, and again after each new sender is added.

## AI agent instructions

Before suggesting a change to SPF, DKIM, or DMARC records, list the senders it affects and check the SPF lookup count after the change. Never suggest `+all`, `?all`, or removing DMARC to fix a delivery problem; find the unaligned sender instead. Do not generate, print, or commit DKIM private keys outside the sending platform or secrets manager. State which mailbox-provider requirement a recommendation depends on and the date it was checked.

## Verification checklist

- [ ] Inventory of every system that sends as each domain, with its envelope and DKIM domains.
- [ ] One SPF record per sending name, at most ten lookups when expanded, ending in `-all` or `~all`.
- [ ] DKIM with your domain, RSA 2,048 bits, `rsa-sha256`; rotation procedure tested.
- [ ] DMARC on every domain with `rua` read by someone; sending domains at `quarantine` or `reject`; `np=reject` on organizational domains.
- [ ] Non-sending domains publish null MX, SPF `-all`, and DMARC `reject`.
- [ ] Gmail, Yahoo, and Outlook.com bulk-sender requirements met where they apply.
- [ ] MTA-STS and TLS reporting for domains that receive mail.

## References

- [RFC 9989: Domain-based Message Authentication, Reporting, and Conformance (DMARC)](https://www.rfc-editor.org/rfc/rfc9989.html), with RFC 9990 (aggregate reporting) and RFC 9991 (failure reporting); [dmarc.org announcement](https://dmarc.org/2026/05/ietf-publishes-updated-dmarc-specification/) (May 2026)
- [RFC 7208: Sender Policy Framework](https://www.rfc-editor.org/rfc/rfc7208)
- [RFC 6376: DKIM Signatures](https://www.rfc-editor.org/rfc/rfc6376), [RFC 8301: Cryptographic Algorithm and Key Usage Update to DKIM](https://www.rfc-editor.org/rfc/rfc8301), [RFC 8463: Ed25519 for DKIM](https://www.rfc-editor.org/rfc/rfc8463)
- [RFC 7505: A "Null MX" No Service Resource Record](https://www.rfc-editor.org/rfc/rfc7505)
- [RFC 8461: SMTP MTA Strict Transport Security](https://www.rfc-editor.org/rfc/rfc8461), [RFC 8460: SMTP TLS Reporting](https://www.rfc-editor.org/rfc/rfc8460), [RFC 7672: SMTP Security via Opportunistic DANE TLS](https://www.rfc-editor.org/rfc/rfc7672)
- [RFC 8058: One-Click Unsubscribe](https://www.rfc-editor.org/rfc/rfc8058); [RFC 8617: ARC](https://www.rfc-editor.org/rfc/rfc8617)
- [Gmail email sender guidelines](https://support.google.com/a/answer/81126)
- [Outlook.com: fix NDR error 550 5.7.515](https://support.microsoft.com/en-us/outlook/fix-ndr-error-550-5-7-515-in-outlook-com) and [Outlook's requirements for high-volume senders](https://techcommunity.microsoft.com/blog/microsoftdefenderforoffice365blog/strengthening-email-ecosystem-outlook%E2%80%99s-new-requirements-for-high%E2%80%90volume-senders/4399730)

## Last reviewed

2026-12-07. Sources checked on that date. Review again when a mailbox provider changes its sender requirements and when DMARC implementations adopt RFC 9989 widely.
