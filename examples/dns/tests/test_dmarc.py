from __future__ import annotations

import dns.name
import pytest

from dnslab import dmarc
from dnslab.records import Records
from tests.conftest import MakeRecords


def test_the_author_domain_uses_its_own_p_tag(records: Records) -> None:
    policy = dmarc.discover(records, "example.com")
    assert (policy.disposition, policy.record_domain) == ("reject", "example.com")


def test_an_existing_subdomain_without_a_record_gets_sp(records: Records) -> None:
    policy = dmarc.discover(records, "shop.example.com")
    assert (policy.disposition, policy.record_domain) == ("quarantine", "example.com")
    assert policy.organizational_domain == "example.com"


def test_a_non_existent_subdomain_gets_np(records: Records) -> None:
    # Spoofers favour names that do not exist; np=reject covers all of them at once.
    assert dmarc.discover(records, "billing-update.example.com").disposition == "reject"


def test_without_np_a_non_existent_subdomain_falls_back_to_sp(make_records: MakeRecords) -> None:
    records = make_records(("example.org.", '_dmarc TXT "v=DMARC1; p=reject; sp=none"\n'))
    assert dmarc.discover(records, "nowhere.example.org").disposition == "none"


def test_the_organizational_domain_record_wins_over_an_intermediate_one(
    make_records: MakeRecords,
) -> None:
    # RFC 9989, section 4.10.2 example: records at mail.example.org and example.org.
    records = make_records(
        (
            "example.org.",
            '_dmarc TXT "v=DMARC1; p=reject; sp=reject"\n'
            '_dmarc.mail TXT "v=DMARC1; p=none"\n'
            "a.mail A 192.0.2.1\n",
        )
    )
    policy = dmarc.discover(records, "a.mail.example.org")
    assert (policy.organizational_domain, policy.disposition) == ("example.org", "reject")


def test_psd_n_makes_its_own_domain_the_organizational_domain(make_records: MakeRecords) -> None:
    records = make_records(
        (
            "example.org.",
            '_dmarc TXT "v=DMARC1; p=reject"\n'
            '_dmarc.mail TXT "v=DMARC1; p=none; sp=quarantine; psd=n"\n'
            "a.mail A 192.0.2.1\n",
        )
    )
    policy = dmarc.discover(records, "a.mail.example.org")
    assert (policy.organizational_domain, policy.disposition) == ("mail.example.org", "quarantine")


def test_a_public_suffix_policy_covers_registrations_without_their_own(
    make_records: MakeRecords,
) -> None:
    # A registry that publishes psd=y protects names under it that publish nothing.
    records = make_records(
        ("test.", '_dmarc TXT "v=DMARC1; p=reject; np=reject; psd=y"\n'),
        ("shop.test.", "@ A 192.0.2.30\n"),
    )
    existing = dmarc.discover(records, "shop.test")
    assert (existing.organizational_domain, existing.record_domain) == ("shop.test", "test")
    assert existing.disposition == "reject"
    assert dmarc.discover(records, "ghost.test").disposition == "reject"  # np, from the registry


@pytest.mark.parametrize(
    ("record", "applies", "disposition"),
    [
        ("v=DMARC1; p=block; rua=mailto:reports@example.org", True, "none"),
        ("v=DMARC1; p=block", False, None),
        ("v=DMARC1; p=reject; sp=strict; rua=mailto:reports@example.org", True, "none"),
    ],
)
def test_an_invalid_policy_falls_back_to_none_only_with_a_report_address(
    make_records: MakeRecords, record: str, applies: bool, disposition: str | None
) -> None:
    records = make_records(("example.org.", f'_dmarc TXT "{record}"\n'))
    policy = dmarc.discover(records, "example.org")
    assert (policy.applies, policy.disposition) == (applies, disposition)


def test_two_dmarc_records_cancel_each_other(make_records: MakeRecords) -> None:
    records = make_records(
        (
            "example.org.",
            '_dmarc TXT "v=DMARC1; p=reject"\n_dmarc TXT "v=DMARC1; p=quarantine"\n',
        )
    )
    assert not dmarc.discover(records, "example.org").applies


def test_the_walk_sends_at_most_eight_queries(make_records: MakeRecords) -> None:
    class Counting(Records):
        def __init__(self, records: Records) -> None:
            super().__init__(*records.zones)
            self.queried: list[str] = []

        def txt(self, name: str | dns.name.Name) -> list[str]:
            self.queried.append(str(name))
            return super().txt(name)

    base = make_records(("example.org.", '_dmarc TXT "v=DMARC1; p=reject"\n'))
    counting = Counting(base)
    deep = "a.b.c.d.e.f.g.h.i.example.org"  # eleven labels
    assert dmarc.discover(counting, deep).disposition == "reject"
    assert len(counting.queried) == 8
    assert counting.queried[1] == "_dmarc.e.f.g.h.i.example.org"  # shortened to seven labels


@pytest.mark.parametrize(
    ("spf_domain", "dkim_domains", "result"),
    [
        ("bounces.example.com", (), "pass"),  # relaxed SPF alignment, same organization
        (None, ("example.com",), "pass"),
        (None, ("mail.example.com",), "pass"),  # relaxed DKIM alignment
        ("esp.example.net", ("esp.example.net",), "fail"),  # the provider's own domain
        (None, (), "fail"),
    ],
)
def test_only_identifiers_of_the_same_organization_align(
    records: Records, spf_domain: str | None, dkim_domains: tuple[str, ...], result: str
) -> None:
    outcome, _ = dmarc.evaluate(
        records, "example.com", spf_pass_domain=spf_domain, dkim_pass_domains=dkim_domains
    )
    assert outcome == result


def test_strict_alignment_needs_the_exact_domain(make_records: MakeRecords) -> None:
    records = make_records(("example.org.", '_dmarc TXT "v=DMARC1; p=reject; adkim=s"\n'))
    outcome, _ = dmarc.evaluate(records, "example.org", dkim_pass_domains=("mail.example.org",))
    assert outcome == "fail"
