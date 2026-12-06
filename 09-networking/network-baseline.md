---
id: networking.baseline
status: draft
owner: Network Engineering
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Network engineering baseline

## Objective

Make network paths, trust boundaries, exposure, and failure behavior explicit.

## Design requirements

Document public and private endpoints, DNS ownership, ingress and egress, subnet/address plan, routing, NAT, firewalls/security groups, service discovery, load balancing, proxies, CDNs, and administration paths. Segment environments and sensitive workloads; restrict inbound and outbound access to justified destinations. Treat internal networks as untrusted and authenticate service identities.

Plan address ranges, subnet capacity, route propagation, and overlapping-network risks before connecting VPCs/VNets or on-premises sites. A VPN needs peer identity, strong tunnel configuration, route restrictions, key/certificate rotation, monitoring, and a tested failover path.

## Layered diagnosis

Use all seven OSI layers as a troubleshooting vocabulary: physical, data link, network, transport, session, presentation, and application. The Internet protocol suite commonly uses link, internet, transport, and application layers; the mapping is not one-to-one. Ethernet/Wi-Fi and IP routing, TCP/UDP, TLS, DNS, and HTTP help locate evidence, but do not assume each maps perfectly to one OSI layer. Diagnose from name resolution and route, through connection and TLS, to HTTP/application response; collect evidence at each boundary.

TCP provides an ordered byte stream, not application message boundaries. UDP has different delivery semantics. Applications must define framing, retries, deadlines, and duplicate handling at their own layer.

Use HTTPS with supported TLS configuration and current platform guidance. Manage certificate issuance, rotation, expiry monitoring, and private-key access. Do not disable certificate validation to work around trust issues.

Set explicit connection, request, and idle timeouts. Align them across client, proxy, load balancer, service, and downstream dependency. Use bounded connection pools and queues. Retries must be bounded and safe. Monitor DNS, TLS, connection failure, latency, saturation, and packet/flow policy where available.

For WebSockets, define authentication, origin policy, idle timeout, heartbeat, backpressure, maximum message size, reconnect jitter, and authorization on each relevant message. Do not equate an open connection with continuing authorization.

## Cloud and on-premises

Use current provider guidance for VPC/VNet routing, private endpoints, NAT, network ACLs, transit, and managed firewalls. On-premises designs also specify physical redundancy, routing ownership, VPN or dedicated link recovery, DNS dependencies, and change windows.

## AI agent instructions

Trace the full request path and identify exposed boundaries. Never open firewall rules broadly as a debugging shortcut; propose the narrow rule and expiry/owner.

## References

- RFC 9293 TCP: https://www.rfc-editor.org/rfc/rfc9293
- RFC 1034 DNS concepts: https://www.rfc-editor.org/rfc/rfc1034
- RFC 8446 TLS 1.3: https://www.rfc-editor.org/rfc/rfc8446
- IETF BCP 195 TLS recommendations: https://www.rfc-editor.org/rfc/rfc9325
- NIST Zero Trust Architecture SP 800-207: https://www.nist.gov/publications/zero-trust-architecture

## Last reviewed

2026-12-05
