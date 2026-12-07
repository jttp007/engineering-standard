from __future__ import annotations

import pytest

from dnslab import caa
from dnslab.records import Records
from tests.conftest import MakeRecords

ACCOUNT = "https://acme-v02.api.letsencrypt.org/acme/acct/123456"


def test_the_named_ca_account_and_method_may_issue(records: Records) -> None:
    decision = caa.may_issue(
        records, "shop.example.com", "letsencrypt.org", account_uri=ACCOUNT, method="dns-01"
    )
    assert decision.allowed
    assert decision.relevant_at == "example.com"  # inherited from the parent domain


@pytest.mark.parametrize(
    ("ca", "account", "method"),
    [
        ("letsencrypt.org", "https://acme-v02.api.letsencrypt.org/acme/acct/999", "dns-01"),
        ("letsencrypt.org", ACCOUNT, "http-01"),
        ("pki.goog", None, "dns-01"),
    ],
    ids=["another-account", "another-method", "another-ca"],
)
def test_anything_else_is_refused(
    records: Records, ca: str, account: str | None, method: str
) -> None:
    decision = caa.may_issue(records, "example.com", ca, account_uri=account, method=method)
    assert not decision.allowed


def test_issuewild_semicolon_forbids_wildcards_even_for_the_allowed_ca(records: Records) -> None:
    decision = caa.may_issue(
        records, "*.example.com", "letsencrypt.org", account_uri=ACCOUNT, method="dns-01"
    )
    assert (decision.allowed, decision.reason) == (False, "no matching issuewild")


def test_the_closest_records_replace_the_parent_records(records: Records) -> None:
    assert caa.may_issue(records, "internal.example.com", "pki.example.net").allowed
    refused = caa.may_issue(
        records, "internal.example.com", "letsencrypt.org", account_uri=ACCOUNT, method="dns-01"
    )
    assert not refused.allowed


def test_a_cname_hands_caa_control_to_the_target(records: Records) -> None:
    # cdn.example.com points at a provider; the provider's CAA decides, not example.com's.
    assert caa.may_issue(records, "cdn.example.com", "pki.goog").allowed
    assert not caa.may_issue(
        records, "cdn.example.com", "letsencrypt.org", account_uri=ACCOUNT, method="dns-01"
    ).allowed


def test_without_caa_any_ca_may_issue(make_records: MakeRecords) -> None:
    records = make_records(("example.org.", "@ A 192.0.2.1\n"))
    assert caa.may_issue(records, "example.org", "any-ca.example").allowed


@pytest.mark.parametrize(("flags", "allowed"), [(128, False), (0, True)])
def test_unknown_properties_block_issuance_only_when_critical(
    make_records: MakeRecords, flags: int, allowed: bool
) -> None:
    records = make_records(
        ("example.org.", f'@ CAA 0 issue "letsencrypt.org"\n@ CAA {flags} future "x"\n')
    )
    assert caa.may_issue(records, "example.org", "letsencrypt.org").allowed is allowed
