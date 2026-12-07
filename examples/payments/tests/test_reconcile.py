import pytest

from paylab.money import CurrencyMismatch, Money
from paylab.reconcile import Mismatch, SettlementLine, net_settlement, reconcile


def usd(text: str) -> Money:
    return Money.parse(text, "USD")


def line(reference: str, gross: str, fee: str = "0.00") -> SettlementLine:
    return SettlementLine(reference, usd(gross), usd(fee))


def test_clean_report_matches_everything() -> None:
    report = reconcile(
        {"ch_1": usd("100.00"), "re_1": usd("-25.00")},
        [line("ch_1", "100.00", "3.20"), line("re_1", "-25.00")],
    )
    assert report.clean
    assert report.matched == ("ch_1", "re_1")


def test_every_kind_of_difference_is_reported() -> None:
    internal = {"ch_1": usd("100.00"), "ch_2": usd("50.00"), "ch_3": usd("10.00")}
    lines = [
        line("ch_1", "100.00"),
        line("ch_2", "49.99"),
        line("ch_4", "70.00"),
        line("ch_4", "70.00"),
    ]
    report = reconcile(internal, lines)
    assert not report.clean
    assert report.matched == ("ch_1",)
    assert report.mismatched == (Mismatch("ch_2", usd("50.00"), usd("49.99")),)
    assert report.missing_internally == ("ch_4",)
    assert report.missing_at_provider == ("ch_3",)
    assert report.duplicated == ("ch_4",)


def test_one_minor_unit_is_a_difference() -> None:
    report = reconcile({"ch_1": usd("100.00")}, [line("ch_1", "100.01")])
    assert not report.clean


def test_currency_difference_is_a_mismatch() -> None:
    report = reconcile(
        {"ch_1": usd("100.00")},
        [SettlementLine("ch_1", Money.parse("100.00", "PAB"), Money.zero("PAB"))],
    )
    assert len(report.mismatched) == 1


def test_net_settlement_equals_gross_minus_fees() -> None:
    lines = [line("ch_1", "100.00", "3.20"), line("ch_2", "50.00", "1.75"), line("re_1", "-25.00")]
    assert net_settlement(lines, "USD") == usd("120.05")


def test_net_settlement_refuses_mixed_currencies() -> None:
    lines = [line("ch_1", "100.00"), SettlementLine("ch_2", Money(100, "EUR"), Money(0, "EUR"))]
    with pytest.raises(CurrencyMismatch):
        net_settlement(lines, "USD")
