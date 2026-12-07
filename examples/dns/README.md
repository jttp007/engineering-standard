# DNS and email-authentication examples

Executable evidence for [domains and DNS](../../09-networking/domains-and-dns.md) and [email domain authentication](../../09-networking/email-domain-authentication.md). Every check runs against zone files loaded with dnspython, so no query leaves the machine and the results do not depend on live DNS. The Route 53 configuration that publishes the same protections is in [`examples/infrastructure/terraform-dns`](../infrastructure/terraform-dns/main.tf) and is tested there.

## What it contains

| File | What it does |
| --- | --- |
| `dnslab/records.py` | Answers lookups from zone files the way an authoritative server would, including names that exist only as empty non-terminals; the negative-caching TTL (RFC 2308); and the earliest safe cutover after lowering a TTL. |
| `dnslab/spf.py` | SPF evaluation (RFC 7208, without macros) with the ten-lookup and two-void-lookup limits, and a record check for `+all`, `?all`, a missing `all`, `ptr`, and the fully expanded lookup count. |
| `dnslab/dmarc.py` | DMARC policy discovery with the RFC 9989 DNS tree walk (seven-label shortening, `psd=y` and `psd=n`, `sp` and `np` fallbacks, invalid-policy handling) and relaxed or strict identifier alignment. |
| `dnslab/dkim_keys.py` | DKIM key generation (RSA and Ed25519), key-record checks (RFC 8301 sizes, revoked keys, `h=sha1`, `t=y`), and signing and verification with dkimpy against the offline records. |
| `dnslab/caa.py` | CAA evaluation as a CA performs it (RFC 8659): the climb to the closest record set, CNAME handling, `issue` and `issuewild`, critical flags, and the RFC 8657 `accounturi` and `validationmethods` parameters. |
| `dnslab/dnssec_checks.py` | Zone signing with ECDSA P-256 key-signing and zone-signing keys, DS records, validation from the parent's DS down to an answer, signature-expiry monitoring, and a policy that refuses SHA-1 as RFC 9904 and RFC 9905 require. |
| `dnslab/hygiene.py` | Dangling records that allow subdomain takeover (CNAMEs to unclaimed hosted names, addresses released back to a cloud provider, delegations to zones that no longer exist), compared with an inventory of what you own; and the records a domain that sends no mail needs. |
| `tests/zones/` | `example.com` (the organization: mail, CAA, current and forgotten services) and `example.net` (its email and CDN providers). Addresses come from the documentation ranges. |

## What the tests check

| Test file | Checks |
| --- | --- |
| `test_spf.py` (14) | The published record passes the office range, the MX host, the provider's IPv4 range, and its IPv6 range through a nested include, and fails everyone else; it has no problems. Two SPF records are a permanent error. A record that grew to 18 lookups passes a sender matched early and returns `permerror` after 11 lookups for one listed late. Three empty lookups, or an include of a domain without SPF, are permanent errors. `+all`, `?all`, a missing `all`, and `ptr` are reported. |
| `test_dmarc.py` (18) | The author domain uses `p`; an existing subdomain without a record gets `sp`; a non-existent one gets `np`, or `sp` when `np` is absent. The organizational domain's record wins over an intermediate one, `psd=n` marks its own domain, and a registry's `psd=y` record covers names without their own. An invalid policy becomes `none` only when a report address is present; two records cancel each other; an eleven-label name costs at most eight queries. Relaxed alignment accepts identifiers of the same organization and rejects the provider's own domain; strict alignment needs the exact name. |
| `test_dkim.py` (9) | A 2048-bit key signs and verifies; a changed body or subject fails; a revoked key fails every signature; a 1024-bit key verifies but is reported as weak; a 512-bit key is reported as rejected; `h=sha1` and `t=y` are reported; an Ed25519 key record is well formed and short. |
| `test_caa.py` (10) | Only the named ACME account with DNS validation may issue; another account, method, or CA is refused; `issuewild ";"` forbids wildcards even for the allowed CA; the closest record set replaces the parent's; a CNAME hands the decision to the target; without CAA any CA may issue; an unknown property blocks issuance only when flagged critical. |
| `test_dnssec.py` (6) | A signed answer validates from the parent's DS; an answer changed after signing is bogus; expired signatures make answers bogus, and the earliest expiry is reported for monitoring; publishing a new key-signing key without the old one before the parent has the new DS breaks validation, while double-signing works with the old DS, both, or the new one; SHA-1 is refused for DS records and for signing (dnspython 2.9's default policy still signs with RSASHA1); following the NSEC chain lists every name in the zone. |
| `test_hygiene.py` (6) | Five dangling records are found (a takeover-prone CNAME to an unclaimed Netlify name, a CNAME to a deleted S3 website bucket, a released cloud address, a delegation to a deleted hosted zone, and a CNAME to a name that no longer exists) and records for resources still owned are not; a domain that sends no mail needs a null MX, SPF `-all`, and DMARC `reject`; negative answers are cached for 300 seconds; empty non-terminals exist; a lowered TTL protects a cutover only after the old TTL has passed. |

## Run it

Python 3.12 or newer.

```bash
cd examples/dns
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.lock
pytest && ruff format --check . && ruff check . && mypy
```

## Recorded result

On 2026-12-07 in a Linux container: 63 passed on Python 3.14.6 and on Python 3.12.3, three consecutive runs on 3.14. Tools: dnspython 2.9.2, dkimpy 1.1.8, cryptography 51.0.1, pytest 9.2.0, Ruff 0.17.6, mypy 2.4.1 (strict).

Eleven mutations each failed at least one test: raising the SPF lookup limit to 20; ignoring `np`; walking every label instead of shortening long names to seven; ignoring `issuewild`; ignoring `accounturi`; not following CNAMEs for CAA; allowing RSASHA1 signing; trusting every DNSKEY without matching the DS; skipping the delegation check; accepting 512-bit DKIM keys; and using the SOA TTL alone for negative caching.

One finding came from the tests: dnspython 2.9's default DNSSEC policy refuses SHA-1 DS records but still signs with RSASHA1 (algorithm 5), which RFC 9905 (November 2025) prohibits. The example passes its own stricter policy everywhere it signs or validates.

## Limits

- Offline zone data only. Real resolvers add caching, EDNS, truncation and TCP fallback, rate limits, and network failures, and a validating resolver's behaviour (SERVFAIL, negative trust anchors) is not exercised.
- The SPF evaluator ignores macros, `exp=`, and `ptr` matching; DMARC reporting and ARC are not implemented; DKIM signing uses RSA only, because Ed25519 signing in dkimpy needs an extra library.
- dnspython 2.9 cannot sign with NSEC3, so NSEC3 (with zero extra iterations and no salt, RFC 9276) is described but not tested. Key rollovers are shown with a single zone and no timing (TTLs and propagation delays are not simulated).
- The takeover check compares records with an inventory you supply; it does not query providers to see whether a name is claimable.
