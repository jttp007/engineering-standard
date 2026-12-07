---
id: networking.baseline
status: draft
owner: Network Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Network engineering baseline

## Objective

Make network paths, trust boundaries, exposure, and failure behavior explicit, so that every connection is intended, authenticated, encrypted, bounded in time, and observable.

## Scope

This page is the entry point for networking. It sets the requirements for every system and routes to the focused standards:

| Topic | Read |
| --- | --- |
| TLS versions, certificate verification, mutual TLS, certificate lifetimes and renewal | [TLS and certificates](tls-and-certificates.md) |
| Timeouts, deadlines, retries, backoff, retry budgets, health checks, draining, idle-timeout alignment | [Timeouts, retries, and load balancing](timeouts-retries-and-load-balancing.md) |
| Reverse proxy configuration, forwarded headers, request limits | [Nginx guide](../14-technology-standards/infrastructure/nginx.md) |
| Kubernetes network policy and ingress | [Kubernetes guide](../14-technology-standards/infrastructure/kubernetes.md) |
| Cloud networks, private endpoints, account boundaries | [Cloud platforms guide](../14-technology-standards/infrastructure/cloud-platforms.md) |
| Registering and protecting domains, public DNS, DNSSEC, CAA, dangling records | [Domains and DNS](domains-and-dns.md) |
| SPF, DKIM, DMARC, mailbox-provider sender rules, MTA-STS | [Email domain authentication](email-domain-authentication.md) |
| CDN and edge providers, hosting on Cloudflare, AWS, or Google Cloud | [Hosting and edge](../08-infrastructure/hosting-and-edge.md) |

Executable evidence for this section is in the [networking examples](../examples/networking/README.md) and, for network policy, the [infrastructure examples](../examples/infrastructure/README.md).

## Requirements for every system

1. **Inventory the paths.** Document public and private endpoints, DNS names and their owners, ingress and egress flows, the address plan, routing and NAT, firewalls or security groups, load balancers, proxies, CDNs, and administration paths. Each flow has an owner and a reason.
2. **Segment by trust.** Put workloads in zones by exposure and sensitivity (public edge, application, data, administration, and third-party connectivity), separate environments, and allow only the flows the inventory names. Inside a cluster, start each namespace from a default-deny network policy; the infrastructure example shows a client outside the allowed set being blocked.
3. **Treat internal networks as untrusted.** Authenticate service identities (mutual TLS or workload identity) and authorize each call; a private address is not a credential. Segmentation reduces blast radius but cannot stop abuse over an allowed path.
4. **Control egress.** Deny outbound traffic by default from workloads that do not need it, and route what remains through NAT with logging or an egress proxy with a destination allowlist. Uncontrolled egress is how compromised workloads exfiltrate data and reach command servers.
5. **Encrypt and verify** every path that carries credentials, data, or service calls, as set out in [TLS and certificates](tls-and-certificates.md).
6. **Bound every wait** with timeouts and deadlines, and retry only safely, as set out in [timeouts, retries, and load balancing](timeouts-retries-and-load-balancing.md).
7. **Observe the network.** Collect DNS failures, connection errors and resets, TLS handshake failures, latency percentiles, saturation, and flow logs or policy-denial logs where available, and alert on the ones that indicate user impact.
8. **Change networks through review.** Firewall, routing, and DNS changes go through infrastructure as code or a reviewed change with an owner, a rollback path, and, for temporary rules, an expiry date.

## DNS fundamentals

- DNS is a dependency of almost every request. Run at least two resolvers per site or use the platform resolver, monitor resolution latency and failures (including `SERVFAIL` and `NXDOMAIN` rates), and know what happens to your service when DNS is slow.
- Choose TTLs deliberately: long enough to absorb resolver outages, short enough for planned failovers. Lower a record's TTL well before a planned change, because resolvers keep the old TTL until it expires. Negative answers are cached too.
- Clients must handle names that return several addresses, and both IPv4 and IPv6 (Happy Eyeballs, RFC 8305), and must re-resolve rather than cache an address for the life of the process.
- Keep internal and external zones separate, and remove records for deleted resources promptly: a dangling record pointing at a released cloud address or a deleted bucket can be taken over by someone else ([domains and DNS](domains-and-dns.md) shows how to find them).

## Addressing, routing, and VPNs

Plan address ranges, subnet capacity, and route propagation before connecting VPCs, VNets, or on-premises sites, and avoid overlapping ranges, which are expensive to fix later. Prefer private connectivity (private endpoints, peering, transit gateways) over public paths for managed services. A VPN needs peer identity, strong tunnel configuration, route restrictions, key and certificate rotation, monitoring, and a tested failover path. Plan for IPv6, at least at the edge: many mobile networks are IPv6-first, and cloud providers now charge for public IPv4 addresses.

## Worked decision example

A public API in one cloud region calls its PostgreSQL database and an external payment provider.

| Decision | Choice | Reason |
| --- | --- | --- |
| Trust zones | Public load balancer in public subnets; API instances and the database in private subnets; administration only through a bastion-less session manager with SSO. | Only the load balancer is reachable from the internet; no SSH port is open. |
| Ingress | Load balancer accepts 443 only; API accepts traffic only from the load balancer's security group; database accepts 5432 only from the API's security group. | Rules reference identities (groups), not address ranges. |
| Egress | API may reach the payment provider's API host through an egress proxy with an allowlist; the database has no egress. | A compromised API instance cannot send data to arbitrary hosts. |
| DNS | Internal names in a private zone; the payment provider's name resolved through the platform resolver; record TTL of 300 s, lowered to 60 s a day before a planned migration. | Fast failover when planned, cache protection otherwise. |
| TLS | Public certificate on the load balancer renewed by the cloud certificate manager; re-encryption to the API with an internal CA; the database requires TLS with certificate verification (`sslmode=verify-full` in libpq). | Every hop encrypted and verified. |
| Timeouts | Client-facing deadline 10 s at the load balancer; API request deadline 8 s; database statement timeout 2 s; payment call connect 1 s and deadline 5 s; API keep-alive idle timeout 75 s against the load balancer's 60 s. | Timeouts shrink along the path; idle timeouts grow towards the backend. |
| Retries | No retries at the load balancer; the API retries payment calls only with an idempotency key, at most three attempts within the deadline, with jitter and a 10% budget. | One retrying layer, and no duplicate charges. |

## Layered diagnosis

Use the seven OSI layers as a troubleshooting vocabulary: physical, data link, network, transport, session, presentation, and application. The internet protocol suite uses link, internet, transport, and application layers, and the mapping is not one-to-one. Diagnose from name resolution and route, through connection and TLS, to the HTTP or application response, and collect evidence at each boundary:

1. **Name:** does the name resolve, to the expected addresses, from the failing client's resolver (`dig`, `getent hosts`)?
2. **Route and reachability:** is there a route and does a TCP connection open (`ip route get`, `nc -vz`, flow logs, security-group or policy denials)?
3. **TLS:** does the handshake complete, with the expected certificate and protocol version (`openssl s_client -connect host:443 -servername host`)?
4. **Application:** what status, headers, and timing does the server return (`curl -v` with explicit timeouts), and what do its logs say for that request ID?

TCP provides an ordered byte stream, not message boundaries; UDP has different delivery semantics. Applications define their own framing, retries, deadlines, and duplicate handling.

## WebSockets and long-lived connections

Define authentication, origin checks, idle timeout, heartbeats, backpressure, maximum message size, reconnect with jittered backoff, and authorization on each relevant message. An open connection is not continuing authorization: re-check permissions on sensitive actions and close connections when a session ends. Make sure every proxy on the path allows the connection's lifetime and forwards the upgrade.

## Cloud and on-premises

Use current provider guidance for VPC or VNet routing, private endpoints, NAT, network ACLs, transit, and managed firewalls, and record which provider behaviors you rely on. On-premises designs also specify physical redundancy, routing ownership, VPN or dedicated-link recovery, DNS dependencies, and change windows.

## AI agent instructions

Trace the full request path and identify each exposed boundary before changing network configuration. Never open firewall rules or security groups broadly as a debugging shortcut, and never disable TLS verification; propose the narrow rule with an owner and an expiry instead. State the timeout, retry, and TLS behavior of every network call you add.

## Verification checklist

- [ ] Flow inventory with owners; default-deny between zones and namespaces; egress restricted.
- [ ] Service identities authenticated; internal traffic encrypted and verified.
- [ ] Timeouts, deadlines, and retry policies set and tested for every dependency.
- [ ] DNS dependencies monitored; TTLs chosen; dangling records removed.
- [ ] Network changes reviewed, versioned, and reversible; temporary rules expire.
- [ ] Diagnosis runbook covers name, route, TLS, and application layers.

## References

- [RFC 9293: TCP](https://www.rfc-editor.org/rfc/rfc9293)
- [RFC 1034: DNS concepts](https://www.rfc-editor.org/rfc/rfc1034) and [RFC 2308: negative caching](https://www.rfc-editor.org/rfc/rfc2308)
- [RFC 8305: Happy Eyeballs version 2](https://www.rfc-editor.org/rfc/rfc8305)
- [RFC 8446: TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446) and [BCP 195](https://www.rfc-editor.org/bcp/bcp195)
- [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [NIST SP 800-207: Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final)
- [Kubernetes network policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)

## Last reviewed

2026-12-07
