"""Zone hygiene: dangling records that allow subdomain takeover, and domains that never
send mail but can still be spoofed."""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass, field

import dns.rdatatype
from dns.rdtypes.ANY.CNAME import CNAME
from dns.rdtypes.ANY.MX import MX
from dns.rdtypes.ANY.NS import NS

from dnslab import dmarc, spf
from dnslab.records import Records

# Hosted services where anyone can claim a free name; a record pointing at an
# unclaimed one lets them serve content on your subdomain.
CLAIMABLE_SUFFIXES = (
    ".s3-website-us-east-1.amazonaws.com",
    ".s3.amazonaws.com",
    ".cloudfront.net",
    ".elasticbeanstalk.com",
    ".azurewebsites.net",
    ".cloudapp.azure.com",
    ".trafficmanager.net",
    ".blob.core.windows.net",
    ".github.io",
    ".herokudns.com",
    ".netlify.app",
    ".pages.dev",
    ".vercel-dns.com",
)


@dataclass
class Inventory:
    """What you actually own today, exported from the cloud and hosting accounts."""

    hostnames: set[str] = field(default_factory=set)
    addresses: set[str] = field(default_factory=set)
    hosted_zones: dict[str, set[str]] = field(default_factory=dict)  # zone -> its name servers
    cloud_ranges: tuple[str, ...] = ()  # provider ranges where released IPs get reused


@dataclass(frozen=True)
class Finding:
    name: str
    rdtype: str
    target: str
    risk: str


def dangling_records(records: Records, inventory: Inventory) -> list[Finding]:
    findings = []
    networks = [ipaddress.ip_network(cidr) for cidr in inventory.cloud_ranges]
    for zone in records.zones:
        apex = zone.origin
        for name, rdataset in zone.iterate_rdatasets():
            owner = name.to_text().rstrip(".")
            for rdata in rdataset:
                if isinstance(rdata, CNAME):
                    target = rdata.target.to_text().rstrip(".").lower()
                    claimable = target.endswith(CLAIMABLE_SUFFIXES)
                    if claimable and target not in inventory.hostnames:
                        findings.append(Finding(owner, "CNAME", target, "takeover"))
                    elif records.zone_for(target) is not None and not records.exists(target):
                        findings.append(Finding(owner, "CNAME", target, "broken"))
                elif rdataset.rdtype in (dns.rdatatype.A, dns.rdatatype.AAAA):
                    address = ipaddress.ip_address(rdata.to_text())
                    in_cloud = any(address in network for network in networks)
                    if in_cloud and rdata.to_text() not in inventory.addresses:
                        findings.append(Finding(owner, "A/AAAA", rdata.to_text(), "takeover"))
                elif isinstance(rdata, NS) and name != apex:
                    servers = inventory.hosted_zones.get(owner)
                    target = rdata.target.to_text().rstrip(".").lower()
                    if servers is None or target not in servers:
                        findings.append(Finding(owner, "NS", target, "takeover"))
    return sorted(set(findings), key=lambda finding: (finding.name, finding.target))


def non_sending_domain_problems(records: Records, domain: str) -> list[str]:
    """A domain that sends no mail should say so, or anyone can send as it."""
    problems = []
    exchanges = [r for r in records.rdatas(domain, "MX") if isinstance(r, MX)]
    if not (len(exchanges) == 1 and exchanges[0].exchange.to_text() == "."):
        problems.append("publish a null MX ('0 .', RFC 7505)")
    texts = spf.spf_records(records, domain)
    if texts != ["v=spf1 -all"]:
        problems.append("publish SPF 'v=spf1 -all'")
    policy = dmarc.discover(records, domain)
    if policy.disposition != "reject":
        problems.append("publish DMARC p=reject")
    return problems
