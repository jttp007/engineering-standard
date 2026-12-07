"""An offline view of DNS data loaded from zone files, so checks run without a network.

`Records` answers the questions the checks need (which records exist at a name, and
whether the name exists at all) from one or more zones, the way an authoritative
server for those zones would.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

import dns.name
import dns.rdata
import dns.rdataset
import dns.rdatatype
import dns.zone
from dns.rdtypes.ANY.SOA import SOA


def _name(value: str | dns.name.Name) -> dns.name.Name:
    if isinstance(value, dns.name.Name):
        return value
    return dns.name.from_text(value.rstrip(".") + ".")


class Records:
    """Look up records in the loaded zones; names outside every zone have no data."""

    def __init__(self, *zones: dns.zone.Zone) -> None:
        # Longest origin first, so a delegated child zone wins over its parent.
        self.zones = sorted(zones, key=lambda zone: len(zone.origin or dns.name.root), reverse=True)

    @classmethod
    def from_files(cls, *paths: Path) -> Records:
        zones = []
        for path in paths:
            origin = path.name.removesuffix(".zone") + "."
            zones.append(dns.zone.from_file(str(path), origin=origin, relativize=False))
        return cls(*zones)

    @classmethod
    def from_text(cls, origin: str, text: str) -> Records:
        return cls(dns.zone.from_text(text, origin=origin, relativize=False))

    def zone_for(self, name: str | dns.name.Name) -> dns.zone.Zone | None:
        target = _name(name)
        for zone in self.zones:
            if zone.origin is not None and target.is_subdomain(zone.origin):
                return zone
        return None

    def rdataset(
        self, name: str | dns.name.Name, rdtype: str | dns.rdatatype.RdataType
    ) -> dns.rdataset.Rdataset | None:
        zone = self.zone_for(name)
        if zone is None:
            return None
        return zone.get_rdataset(_name(name), rdtype)

    def rdatas(
        self, name: str | dns.name.Name, rdtype: str | dns.rdatatype.RdataType
    ) -> list[dns.rdata.Rdata]:
        rdataset = self.rdataset(name, rdtype)
        return list(rdataset) if rdataset is not None else []

    def txt(self, name: str | dns.name.Name) -> list[str]:
        """Each TXT record at the name, with its character strings joined as RFC 7208 does."""
        return [
            b"".join(rdata.strings).decode("ascii", "replace")  # type: ignore[attr-defined]
            for rdata in self.rdatas(name, "TXT")
        ]

    def exists(self, name: str | dns.name.Name) -> bool:
        """False where a resolver would get NXDOMAIN; empty non-terminals exist."""
        target = _name(name)
        zone = self.zone_for(target)
        if zone is None:
            return False
        return any(node_name.is_subdomain(target) for node_name in zone.nodes)


def negative_cache_ttl(records: Records, zone_name: str) -> int:
    """How long resolvers may cache "no such name": the lower of the SOA TTL and its
    MINIMUM field (RFC 2308, section 5)."""
    soa_set = records.rdataset(zone_name, "SOA")
    if soa_set is None:
        raise LookupError(f"no SOA record for {zone_name}")
    soa = soa_set[0]
    if not isinstance(soa, SOA):
        raise TypeError("SOA rdataset holds an unexpected record type")
    return min(soa_set.ttl, soa.minimum)


def earliest_cutover(ttl_lowered_at: datetime, previous_ttl: int) -> datetime:
    """The first moment every resolver has dropped the answer cached under the old TTL.

    Lowering a TTL only takes effect once the old TTL has run out, so a change made
    earlier can still be served from caches for up to the old TTL.
    """
    return ttl_lowered_at + timedelta(seconds=previous_ttl)
