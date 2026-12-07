---
id: networking.tls-and-certificates
status: draft
owner: Network Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# TLS and certificates

## Objective

Encrypt and authenticate every network path with TLS that clients actually verify, using certificates that are issued, renewed, and monitored automatically.

## Scope

Covers TLS versions and configuration, certificate verification by clients, private certificate authorities and mutual TLS, certificate lifetimes and renewal, monitoring, and the move to post-quantum key exchange. Proxy-specific settings are in the [Nginx guide](../14-technology-standards/infrastructure/nginx.md). Storing private keys is covered by [secrets management](../06-security/secrets-management.md). CAA records, DNSSEC, and registrar protection are in [domains and DNS](domains-and-dns.md); edge TLS settings on Cloudflare, CloudFront, and Google Cloud are in [hosting and edge](../08-infrastructure/hosting-and-edge.md).

## Current context (checked 2026-12-07)

- **Protocol versions.** BCP 195 now consists of RFC 9852 (July 2026), RFC 9325 (2022), and RFC 8996 (2021). RFC 9852 requires new protocols that use TLS to default to TLS 1.3, with TLS 1.2 allowed only as a non-default option. RFC 8996 deprecated TLS 1.0 and 1.1. RFC 9851 put TLS 1.2 in feature freeze: it gets no new features, including post-quantum key exchange.
- **Public certificate lifetimes are shrinking.** CA/Browser Forum ballot SC-081v3 sets the maximum validity of publicly trusted TLS certificates at 200 days from 2026-03-15, 100 days from 2027-03-15, and 47 days from 2029-03-15. Domain-validation reuse shrinks to 200 days, 100 days, and finally 10 days on the same dates.
- **Let's Encrypt** will issue 64-day certificates by default from 2027-02-10 (in staging since 2026-10-14), and 45-day certificates by default in 2028. Six-day certificates are available on request. Its OCSP service ended on 2025-08-06; revocation is published only through CRLs. ACME Renewal Information (ARI, RFC 9773) lets the CA tell clients when to renew.
- **Host-name matching uses the subject alternative name (SAN) only.** RFC 9525 (2023, replacing RFC 6125) forbids identifying a service by the subject common name. Browsers and Go already ignore it. Python's `ssl` module still falls back to the common name by default; the [networking example](../examples/networking/README.md) shows a CN-only certificate accepted by Python's default context and rejected once the fallback is turned off.
- **Post-quantum key exchange.** OpenSSL 3.5 (the current LTS) offers the hybrid group `X25519MLKEM768` by default, as current browsers do, which protects recorded traffic against later decryption by a quantum computer. NIST IR 8547 (final, October 2026) deprecates RSA, ECDSA, EdDSA, and elliptic-curve Diffie-Hellman after 2030 and disallows them after 2035. Inventory where you use them now.

## Engineering principles

- **An unverified TLS connection is not authenticated.** Encryption without certificate verification protects against passive listeners only; anyone who can intercept the connection can present their own certificate.
- **Certificates expire on schedule; outages from expiry are a process failure.** With lifetimes falling to 47 days, renewal must be automatic and monitored, not a calendar reminder.
- **Prefer the library's defaults over hand-written cipher lists.** A current TLS library (OpenSSL 3.5, BoringSSL, rustls, Go `crypto/tls`, .NET on a supported OS) chooses safer defaults than most custom lists. Set the minimum version explicitly, and leave the suites to the library unless a named compliance profile requires otherwise.

## Requirements

1. Use TLS on every network path that carries credentials, personal or business data, or service-to-service calls, including paths inside a private network or cluster. If TLS terminates at a load balancer or ingress, re-encrypt to the backend unless the hop is on the same host or protected by an equivalent mechanism that is documented.
2. Accept TLS 1.2 and 1.3 only, and set that minimum explicitly in configuration. New protocols and new internal services default to TLS 1.3 (RFC 9852). In the example, OpenSSL 3 refused TLS 1.1 even after the server's minimum was lowered to TLS 1.0, because its default security level also rejects it; the explicit minimum keeps the intent when the library or its defaults change.
3. Clients MUST verify the certificate chain and the host name. Never disable verification: not `verify=False`, `InsecureSkipVerify: true`, `rejectUnauthorized: false`, `NODE_TLS_REJECT_UNAUTHORIZED=0`, `curl -k`, nor a trust-all `TrustManager`. The example shows a client with verification turned off connecting to an impostor's certificate without any error. For a private CA, add that CA to the client's trust configuration.
4. Every certificate names its hosts in the SAN extension. Clients match names against the SAN only; in Python, set `hostname_checks_common_name = False` on client contexts.
5. Automate issuance and renewal (ACME clients, cert-manager, a cloud certificate manager, or an internal CA with an API). Renew when the CA's ARI window opens, or otherwise after about two thirds of the certificate's lifetime. A fixed rule such as "30 days before expiry" stops working as lifetimes shrink: it never leaves a 6-day certificate alone, and gives a 47-day certificate only 17 days of use before renewal.
6. Monitor the certificate that is actually served, from outside the host: expiry, chain, host names, and the protocol versions offered. Alert well before the renewal deadline, and give every certificate a named owner.
7. Generate private keys where they are used, restrict them to the service identity (file mode `0600`, a Kubernetes Secret with limited RBAC, or a KMS or HSM), and never commit them or bake them into images. Have a tested procedure to revoke and replace a certificate after key compromise.
8. For service-to-service traffic on shared networks, use mutual TLS or an equivalent workload identity (for example SPIFFE IDs issued by the platform). Authorize the peer's identity (which service it is), not only the fact that it holds a certificate from your CA.

## Recommended practices

- Run an internal CA for service certificates with short lifetimes (hours to days) and automated issuance, keep the root offline, and issue from an intermediate. Short lifetimes reduce the need for revocation.
- Send HTTP Strict Transport Security (`Strict-Transport-Security`) on public web origins once every subdomain serves HTTPS.
- Watch Certificate Transparency logs for certificates issued for your domains that you did not request.
- Allow TLS 1.3 0-RTT (early data) only for requests that are safe to replay, or leave it off.
- Keep TLS libraries patched and on a supported release, and test that the hybrid post-quantum group is negotiated with your main clients. The ML-KEM-768 key share adds about 1.2 KB to the ClientHello, which has exposed bugs in some middleboxes that expect it to fit one packet.
- When a server rejects a handshake, close the connection gracefully (shut down the write side, then drain briefly). In the example, closing abruptly with unread client data made the kernel send a reset, and the client sometimes saw "connection reset" instead of the alert that explained the rejection.

## Implementation examples

The client and server contexts from the tested [networking example](../examples/networking/README.md) (Python `ssl`):

```python
def client_context(trusted_ca: Path, *, identity: Issued | None = None) -> ssl.SSLContext:
    context = ssl.create_default_context(cafile=str(trusted_ca))  # chain and host-name checks on
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.hostname_checks_common_name = False  # match the SAN only (RFC 9525)
    if identity is not None:  # mutual TLS: present this service's certificate
        context.load_cert_chain(identity.cert_path, identity.key_path)
    return context


def server_context(identity: Issued, *, client_ca: Path | None = None) -> ssl.SSLContext:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(identity.cert_path, identity.key_path)
    if client_ca is not None:  # require a client certificate issued by this CA
        context.verify_mode = ssl.CERT_REQUIRED
        context.load_verify_locations(cafile=client_ca)
    return context
```

What the tests observed (Python 3.12 with OpenSSL 3.0.13, and Python 3.14 with OpenSSL 3.5.7):

| Situation | Result |
| --- | --- |
| Valid chain and SAN | Connected with TLS 1.3. A client capped at TLS 1.2 connected with TLS 1.2. |
| Client offering only TLS 1.1 | Refused by the server: `tlsv1 alert protocol version`. |
| Certificate for another name | `certificate verify failed: Hostname mismatch` |
| Host name only in the CN, no SAN | Accepted by Python's default context; rejected with the CN fallback turned off. |
| Expired certificate | `certificate verify failed: certificate has expired` |
| Certificate from an untrusted CA | `certificate verify failed: unable to get local issuer certificate` |
| Verification disabled, impostor's certificate | Connected without any error. |
| Mutual TLS, no client certificate | The client got `alert certificate required` on its first read (TLS 1.3 reports this after the handshake). |
| Mutual TLS, client certificate from another CA | `alert unknown ca` |

## Anti-patterns

- Disabling verification "temporarily" to fix a certificate error, or shipping a flag that lets users do it.
- Trusting the whole system store for an internal service that should trust only the internal CA, or trusting an internal CA for public destinations.
- Certificates renewed by hand, with expiry tracked in a spreadsheet or calendar.
- Wildcard certificates shared across many services and teams, so one leaked key exposes them all.
- Hand-maintained cipher lists copied from old blog posts; enabling TLS 1.0 or 1.1 "for compatibility" without a dated exception.
- Plain HTTP between a load balancer and backends across a shared network.
- Private keys in Git, container images, CI logs, or tickets.

## Security considerations

TLS protects data in transit between two endpoints; it does not authorize the request (see [authorization](../06-security/authorization.md)). Interception proxies that terminate TLS for inspection become a high-value target and must verify upstream certificates themselves. Revocation is unreliable in many clients, which is why short lifetimes and fast replacement matter more than revocation checks. Record TLS termination points in the threat model.

## Performance considerations

TLS 1.3 completes a full handshake in one round trip, and session resumption avoids repeating the public-key work. Reuse connections (keep-alive, HTTP/2, connection pools) so handshakes are rare. ECDSA P-256 certificates are cheaper to sign with than RSA 3072. Hybrid post-quantum key exchange costs a little more bandwidth and CPU, which is negligible for most services; measure it on high-connection-rate endpoints.

## Testing requirements

- Unit or integration tests for each rejection path the service relies on: wrong host name, expired, untrusted issuer, missing or foreign client certificate. Generate throwaway certificates per test run, as the example does.
- A test that the configured minimum version is enforced.
- After deployment, scan public endpoints with a TLS scanner (for example testssl.sh or SSLyze) and record the result, and check expiry from outside on a schedule.

## AI agent instructions

Never propose disabling certificate verification or lowering the minimum TLS version to make an error go away. Diagnose the cause first: the host name against the SAN, the chain and trust store, the validity dates, and the clock. Never print, copy, or commit private keys. State which TLS library and version a claim depends on.

## Verification checklist

- [ ] TLS on every path that carries credentials, data, or service-to-service calls, with termination points documented.
- [ ] Minimum TLS 1.2 set explicitly; TLS 1.3 negotiated with current clients; no TLS 1.0 or 1.1.
- [ ] Clients verify chain and host name; no verification bypass in code, configuration, or scripts; SAN-only matching.
- [ ] Issuance and renewal automated; renewal at two thirds of the lifetime or by ARI; external expiry monitoring with an owner.
- [ ] Private keys protected and never in source or images; compromise procedure tested.
- [ ] Mutual TLS or workload identity for service-to-service traffic, with authorization on the peer identity.

## References

- [RFC 8446: TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446)
- [BCP 195](https://www.rfc-editor.org/bcp/bcp195): [RFC 9852, New Protocols Using TLS Must Require TLS 1.3](https://www.rfc-editor.org/rfc/rfc9852.html) (July 2026), [RFC 9325](https://www.rfc-editor.org/rfc/rfc9325), [RFC 8996](https://www.rfc-editor.org/rfc/rfc8996)
- [RFC 9851: TLS 1.2 is in Feature Freeze](https://www.rfc-editor.org/rfc/rfc9851)
- [RFC 9525: Service Identity in TLS](https://www.rfc-editor.org/info/rfc9525)
- [RFC 8555: ACME](https://www.rfc-editor.org/rfc/rfc8555) and [RFC 9773: ACME Renewal Information](https://www.rfc-editor.org/rfc/rfc9773)
- [CA/Browser Forum ballot SC-081v3](https://cabforum.org/2025/04/11/ballot-sc081v3-introduce-schedule-of-reducing-validity-and-data-reuse-periods/), with dates as listed in [DigiCert's validity FAQ](https://www.digicert.com/faq/tls-ssl-certificate-validity)
- Let's Encrypt: [64-day certificates](https://letsencrypt.org/2026/10/07/64-day-certs.html), [from 90 to 45 days](https://letsencrypt.org/2025/12/02/from-90-to-45.html), [OCSP end of life](https://letsencrypt.org/2025/08/06/ocsp-service-has-reached-end-of-life.html)
- [NIST IR 8547: Transition to Post-Quantum Cryptography Standards](https://nvlpubs.nist.gov/nistpubs/ir/2026/NIST.IR.8547.pdf) (October 2026)
- [OpenSSL 3.5 release notes](https://openssl-library.org/news/openssl-3.5-notes)
- [Python `ssl` module](https://docs.python.org/3/library/ssl.html)

## Last reviewed

2026-12-07
