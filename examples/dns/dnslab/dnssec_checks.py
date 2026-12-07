"""Sign a zone, build its DS record, and validate answers from the trust anchor down.

The policy follows RFC 9904 (algorithm requirements now kept in the IANA registry) and
RFC 9905, which prohibits signing with the SHA-1 algorithms 5 and 7. dnspython's
default policy still allows signing with them, so this module uses a stricter one.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

import dns.dnssec
import dns.exception
import dns.name
import dns.rdataset
import dns.rdatatype
import dns.rrset
import dns.zone
from cryptography.hazmat.primitives.asymmetric import ec
from dns.dnssectypes import Algorithm, DSDigest
from dns.rdtypes.ANY.DNSKEY import DNSKEY
from dns.rdtypes.ANY.DS import DS
from dns.rdtypes.ANY.RRSIG import RRSIG

KSK_FLAGS = 257  # zone key + secure entry point
ZSK_FLAGS = 256


class StrictPolicy(dns.dnssec.Policy):
    """RFC 9904 and RFC 9905: no MD5, DSA, SHA-1, or GOST for new signatures or DS records."""

    deny_sign = frozenset(
        {
            Algorithm.RSAMD5,
            Algorithm.DSA,
            Algorithm.RSASHA1,
            Algorithm.DSANSEC3SHA1,
            Algorithm.RSASHA1NSEC3SHA1,
            Algorithm.ECCGOST,
        }
    )
    deny_validate = frozenset({Algorithm.RSAMD5, Algorithm.DSA, Algorithm.DSANSEC3SHA1})
    deny_create_ds = frozenset({DSDigest.NULL, DSDigest.SHA1, DSDigest.GOST})

    def __init__(self) -> None:
        super().__init__()  # type: ignore[no-untyped-call]  # dnspython leaves it unannotated

    def ok_to_sign(self, key: DNSKEY) -> bool:
        return key.algorithm not in self.deny_sign

    def ok_to_validate(self, key: DNSKEY) -> bool:
        return key.algorithm not in self.deny_validate

    def ok_to_create_ds(self, algorithm: DSDigest) -> bool:
        return algorithm not in self.deny_create_ds

    def ok_to_validate_ds(self, algorithm: DSDigest) -> bool:
        return algorithm != DSDigest.NULL


STRICT_POLICY = StrictPolicy()


class ValidationFailure(Exception):
    """The answer is bogus: a resolver that validates returns SERVFAIL."""


@dataclass(frozen=True)
class SigningKey:
    private: ec.EllipticCurvePrivateKey
    dnskey: DNSKEY


def new_key(flags: int) -> SigningKey:
    private = ec.generate_private_key(ec.SECP256R1())
    dnskey = dns.dnssec.make_dnskey(private.public_key(), Algorithm.ECDSAP256SHA256, flags)
    return SigningKey(private, dnskey)


def sign(
    zone: dns.zone.Zone,
    keys: list[SigningKey],
    *,
    inception: datetime,
    expiration: datetime,
) -> None:
    """Sign with NSEC; dnspython 2.9 does not sign with NSEC3 yet."""
    dns.dnssec.sign_zone(
        zone,
        keys=[(key.private, key.dnskey) for key in keys],
        inception=inception,
        expiration=expiration,
        policy=STRICT_POLICY,
    )


def ds_record(zone_name: str, ksk: DNSKEY, digest: str = "SHA256") -> DS:
    """The record the parent zone publishes; refuses SHA-1 digests (RFC 9904)."""
    return dns.dnssec.make_ds(dns.name.from_text(zone_name), ksk, digest, policy=STRICT_POLICY)


def _signed(
    zone: dns.zone.Zone, name: dns.name.Name, rdtype: dns.rdatatype.RdataType
) -> tuple[dns.rrset.RRset, dns.rrset.RRset]:
    rdataset = zone.get_rdataset(name, rdtype)
    sigs = zone.get_rdataset(name, dns.rdatatype.RRSIG, covers=rdtype)
    if rdataset is None:
        raise LookupError(f"no {dns.rdatatype.to_text(rdtype)} at {name}")
    if sigs is None:
        raise ValidationFailure(f"{name} {dns.rdatatype.to_text(rdtype)} is not signed")
    rrset = dns.rrset.from_rdata_list(name, rdataset.ttl, list(rdataset))
    sig_rrset = dns.rrset.from_rdata_list(name, sigs.ttl, list(sigs))
    return rrset, sig_rrset


def validate(
    zone: dns.zone.Zone, trusted_ds: list[DS], name: str, rdtype: str, *, now: datetime
) -> dns.rrset.RRset:
    """Validate one answer as a resolver does: DS -> DNSKEY set -> answer."""
    if zone.origin is None:
        raise ValueError("zone has no origin")
    origin = zone.origin
    when = now.timestamp()
    keys, key_sigs = _signed(zone, origin, dns.rdatatype.DNSKEY)
    anchored = dns.rdataset.Rdataset(keys.rdclass, dns.rdatatype.DNSKEY)
    for key in keys:
        if not isinstance(key, DNSKEY) or not key.flags & 1:  # SEP bit: key-signing keys
            continue
        for ds in trusted_ds:
            if dns.dnssec.make_ds(origin, key, ds.digest_type, policy=STRICT_POLICY) == ds:
                anchored.add(key, keys.ttl)
    if not anchored:
        raise ValidationFailure("no DNSKEY matches the parent's DS record")
    try:
        dns.dnssec.validate(keys, key_sigs, {origin: anchored}, now=when, policy=STRICT_POLICY)
        answer, answer_sigs = _signed(
            zone, dns.name.from_text(name), dns.rdatatype.from_text(rdtype)
        )
        dns.dnssec.validate(answer, answer_sigs, {origin: keys}, now=when, policy=STRICT_POLICY)
    except dns.exception.ValidationFailure as error:
        raise ValidationFailure(str(error)) from error
    return answer


def earliest_signature_expiry(zone: dns.zone.Zone) -> datetime:
    """Monitor this: when it passes, validating resolvers return SERVFAIL for the zone."""
    expirations = [
        rdata.expiration
        for _, _, rdata in zone.iterate_rdatas()  # RRSIGs are stored per covered type
        if isinstance(rdata, RRSIG)
    ]
    if not expirations:
        raise LookupError("zone is not signed")
    return datetime.fromtimestamp(min(expirations), tz=UTC)
