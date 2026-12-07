from __future__ import annotations

import pytest

from dnslab import spf
from dnslab.records import Records
from tests.conftest import MakeRecords


@pytest.mark.parametrize(
    ("ip", "expected"),
    [
        ("198.51.100.7", "pass"),  # office range, ip4:
        ("192.0.2.25", "pass"),  # the MX host, mx
        ("203.0.113.130", "pass"),  # provider, include:
        ("2001:db8:5::25", "pass"),  # provider IPv6, nested include:
        ("192.0.2.99", "fail"),  # anyone else, -all
    ],
)
def test_published_record_authorizes_exactly_the_listed_senders(
    records: Records, ip: str, expected: str
) -> None:
    assert spf.evaluate(ip, "example.com", records).result == expected


def test_published_record_has_no_problems(records: Records) -> None:
    assert spf.check_record("example.com", records) == []


def test_two_spf_records_are_a_permanent_error(make_records: MakeRecords) -> None:
    records = make_records(
        ("example.org.", '@ TXT "v=spf1 ip4:192.0.2.0/24 -all"\n@ TXT "v=spf1 mx -all"\n')
    )
    assert spf.evaluate("192.0.2.1", "example.org", records).result == "permerror"
    assert spf.check_record("example.org", records) == ["2 SPF records; receivers return permerror"]


def _bloated(make_records: MakeRecords) -> Records:
    # Six providers, each adding two lookups: a typical record that grew over time.
    providers = "".join(
        f'p{n} TXT "v=spf1 a:mail{n}.example.org include:q{n}.example.org -all"\n'
        f'q{n} TXT "v=spf1 ip4:198.51.100.{n}/32 -all"\n'
        f"mail{n} A 192.0.2.{n}\n"
        for n in range(1, 7)
    )
    includes = " ".join(f"include:p{n}.example.org" for n in range(1, 7))
    return make_records(("example.org.", f'@ TXT "v=spf1 {includes} -all"\n{providers}'))


def test_more_than_ten_lookups_fails_only_for_senders_listed_late(
    make_records: MakeRecords,
) -> None:
    records = _bloated(make_records)
    early = spf.evaluate("192.0.2.1", "example.org", records)  # matched by the first include
    late = spf.evaluate("198.51.100.6", "example.org", records)  # listed in the sixth
    assert early.result == "pass"
    assert (late.result, late.lookups) == ("permerror", 11)
    assert spf.check_record("example.org", records) == [
        "18 DNS-querying terms when fully expanded; the limit is 10"
    ]


def test_more_than_two_empty_lookups_is_a_permanent_error(make_records: MakeRecords) -> None:
    records = make_records(
        (
            "example.org.",
            '@ TXT "v=spf1 a:gone1.example.org a:gone2.example.org mx:gone3.example.org -all"\n',
        )
    )
    result = spf.evaluate("192.0.2.1", "example.org", records)
    assert result.result == "permerror"
    assert "returned no records" in result.detail


def test_include_without_an_spf_record_is_a_permanent_error(make_records: MakeRecords) -> None:
    records = make_records(("example.org.", '@ TXT "v=spf1 include:old-esp.example.org -all"\n'))
    assert spf.evaluate("192.0.2.1", "example.org", records).result == "permerror"


@pytest.mark.parametrize(
    ("record", "problem"),
    [
        ("v=spf1 ip4:192.0.2.0/24 +all", "'+all' lets any server pass or stay neutral"),
        ("v=spf1 ip4:192.0.2.0/24 ?all", "'?all' lets any server pass or stay neutral"),
        ("v=spf1 ip4:192.0.2.0/24", "no 'all' term: unlisted senders get neutral, not fail"),
        ("v=spf1 ptr -all", "'ptr' is deprecated and slow (RFC 7208, section 5.5)"),
    ],
)
def test_weak_records_are_reported(make_records: MakeRecords, record: str, problem: str) -> None:
    records = make_records(("example.org.", f'@ TXT "{record}"\n'))
    assert problem in spf.check_record("example.org", records)
