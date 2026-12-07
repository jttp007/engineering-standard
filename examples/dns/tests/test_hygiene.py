from __future__ import annotations

from datetime import UTC, datetime, timedelta

from dnslab import hygiene
from dnslab.records import Records, earliest_cutover, negative_cache_ttl
from tests.conftest import MakeRecords

INVENTORY = hygiene.Inventory(
    hostnames={"example-status.github.io"},
    addresses={"203.0.113.50"},
    hosted_zones={},
    cloud_ranges=("203.0.113.0/24",),
)


def test_records_pointing_at_released_resources_are_found(records: Records) -> None:
    findings = {(f.name, f.target, f.risk) for f in hygiene.dangling_records(records, INVENTORY)}
    assert findings == {
        ("broken.example.com", "gone.example.com", "broken"),
        ("docs.example.com", "docs.example.com.s3-website-us-east-1.amazonaws.com", "takeover"),
        ("lab.example.com", "ns-123.awsdns-15.com", "takeover"),
        ("legacy.example.com", "203.0.113.77", "takeover"),
        ("old-promo.example.com", "promo-2024.netlify.app", "takeover"),
    }


def test_records_for_resources_still_owned_are_not_reported(records: Records) -> None:
    inventory = hygiene.Inventory(
        hostnames={
            "example-status.github.io",
            "docs.example.com.s3-website-us-east-1.amazonaws.com",
            "promo-2024.netlify.app",
        },
        addresses={"203.0.113.50", "203.0.113.77"},
        hosted_zones={"lab.example.com": {"ns-123.awsdns-15.com"}},
        cloud_ranges=("203.0.113.0/24",),
    )
    findings = hygiene.dangling_records(records, inventory)
    assert [(f.name, f.risk) for f in findings] == [("broken.example.com", "broken")]


def test_a_domain_that_sends_no_mail_must_say_so(make_records: MakeRecords) -> None:
    bare = make_records(("example.org.", "@ A 192.0.2.1\n"))
    assert hygiene.non_sending_domain_problems(bare, "example.org") == [
        "publish a null MX ('0 .', RFC 7505)",
        "publish SPF 'v=spf1 -all'",
        "publish DMARC p=reject",
    ]
    locked = make_records(
        (
            "example.org.",
            '@ MX 0 .\n@ TXT "v=spf1 -all"\n_dmarc TXT "v=DMARC1; p=reject"\n',
        )
    )
    assert hygiene.non_sending_domain_problems(locked, "example.org") == []


def test_negative_answers_are_cached_for_the_lower_of_soa_ttl_and_minimum(
    records: Records,
) -> None:
    # A name created right after someone looked it up stays invisible this long.
    assert negative_cache_ttl(records, "example.com") == 300


def test_empty_non_terminals_exist_and_unknown_names_do_not(records: Records) -> None:
    assert records.exists("b.deep.example.com")
    assert records.exists("deep.example.com")
    assert not records.exists("nothing.example.com")


def test_a_lowered_ttl_protects_a_cutover_only_after_the_old_ttl_has_passed() -> None:
    lowered = datetime(2026, 12, 7, 9, 0, tzinfo=UTC)
    assert earliest_cutover(lowered, previous_ttl=86400) == lowered + timedelta(days=1)
