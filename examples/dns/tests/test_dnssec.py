from __future__ import annotations

from datetime import UTC, datetime, timedelta

import dns.dnssec
import dns.exception
import dns.name
import dns.rdata
import dns.rdataclass
import dns.rdatatype
import dns.zone
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from dns.dnssectypes import Algorithm
from dns.rdtypes.ANY.NSEC import NSEC

from dnslab import dnssec_checks
from dnslab.dnssec_checks import SigningKey, ValidationFailure

NOW = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)
ZONE = """$TTL 3600
@     SOA ns1 hostmaster 2026120701 7200 900 1209600 300
@     NS  ns1
ns1   A   192.0.2.53
@     A   192.0.2.10
www   A   192.0.2.10
api   A   192.0.2.11
"""


def _zone() -> dns.zone.Zone:
    return dns.zone.from_text(ZONE, origin="example.org.", relativize=False)


def _signed(*keys: SigningKey, days: int = 14) -> dns.zone.Zone:
    zone = _zone()
    dnssec_checks.sign(
        zone, list(keys), inception=NOW - timedelta(hours=1), expiration=NOW + timedelta(days=days)
    )
    return zone


@pytest.fixture(scope="module")
def ksk() -> SigningKey:
    return dnssec_checks.new_key(dnssec_checks.KSK_FLAGS)


@pytest.fixture(scope="module")
def zsk() -> SigningKey:
    return dnssec_checks.new_key(dnssec_checks.ZSK_FLAGS)


def test_a_signed_answer_validates_from_the_parent_ds(ksk: SigningKey, zsk: SigningKey) -> None:
    zone = _signed(ksk, zsk)
    ds = dnssec_checks.ds_record("example.org", ksk.dnskey)
    answer = dnssec_checks.validate(zone, [ds], "www.example.org.", "A", now=NOW)
    assert [rdata.to_text() for rdata in answer] == ["192.0.2.10"]
    assert ds.algorithm == Algorithm.ECDSAP256SHA256
    assert ds.digest_type == 2  # SHA-256


def test_an_answer_changed_after_signing_is_bogus(ksk: SigningKey, zsk: SigningKey) -> None:
    zone = _signed(ksk, zsk)
    with zone.writer() as txn:  # an attacker or a broken transfer changes the address
        txn.replace(
            dns.name.from_text("www.example.org."),
            3600,
            dns.rdata.from_text(dns.rdataclass.IN, dns.rdatatype.A, "203.0.113.66"),
        )
    ds = dnssec_checks.ds_record("example.org", ksk.dnskey)
    with pytest.raises(ValidationFailure):
        dnssec_checks.validate(zone, [ds], "www.example.org.", "A", now=NOW)


def test_expired_signatures_take_the_whole_zone_down(ksk: SigningKey, zsk: SigningKey) -> None:
    zone = _signed(ksk, zsk, days=14)
    ds = dnssec_checks.ds_record("example.org", ksk.dnskey)
    expiry = dnssec_checks.earliest_signature_expiry(zone)
    assert expiry == NOW + timedelta(days=14)
    dnssec_checks.validate(zone, [ds], "api.example.org.", "A", now=expiry - timedelta(days=1))
    with pytest.raises(ValidationFailure):
        dnssec_checks.validate(zone, [ds], "api.example.org.", "A", now=expiry + timedelta(hours=1))


def test_removing_the_old_key_before_the_parent_has_the_new_ds_breaks_resolution(
    ksk: SigningKey, zsk: SigningKey
) -> None:
    new_ksk = dnssec_checks.new_key(dnssec_checks.KSK_FLAGS)
    parent_still_has = dnssec_checks.ds_record("example.org", ksk.dnskey)
    rolled_too_early = _signed(new_ksk, zsk)
    with pytest.raises(ValidationFailure, match="no DNSKEY matches"):
        dnssec_checks.validate(
            rolled_too_early, [parent_still_has], "www.example.org.", "A", now=NOW
        )
    # Double-signing keeps both keys published until the parent's DS has been replaced.
    during_rollover = _signed(ksk, new_ksk, zsk)
    new_ds = dnssec_checks.ds_record("example.org", new_ksk.dnskey)
    for parent_ds in ([parent_still_has], [parent_still_has, new_ds], [new_ds]):
        dnssec_checks.validate(during_rollover, parent_ds, "www.example.org.", "A", now=NOW)


def test_sha1_is_refused_for_ds_records_and_signing(ksk: SigningKey) -> None:
    with pytest.raises(dns.exception.DeniedByPolicy):
        dnssec_checks.ds_record("example.org", ksk.dnskey, digest="SHA1")
    rsa_sha1 = dns.dnssec.make_dnskey(_rsa_public_key(), Algorithm.RSASHA1, 257)
    assert dns.dnssec.default_policy.ok_to_sign(rsa_sha1)  # dnspython 2.9 still allows it
    assert not dnssec_checks.STRICT_POLICY.ok_to_sign(rsa_sha1)  # RFC 9905 prohibits it


def _rsa_public_key() -> rsa.RSAPublicKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048).public_key()


def test_nsec_records_let_anyone_list_every_name_in_the_zone(
    ksk: SigningKey, zsk: SigningKey
) -> None:
    zone = _signed(ksk, zsk)
    # Follow the NSEC chain from the apex, as a zone-walking tool does with queries.
    seen: list[str] = []
    name = zone.origin
    assert name is not None
    while True:
        seen.append(name.to_text())
        nsec = zone.get_rdataset(name, dns.rdatatype.NSEC)
        assert nsec is not None
        record = nsec[0]
        assert isinstance(record, NSEC)
        name = record.next
        if name == zone.origin:
            break
    assert sorted(seen) == sorted(node.to_text() for node in zone.nodes)
    assert "api.example.org." in seen
