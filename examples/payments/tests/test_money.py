from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal

import pytest

from paylab.money import (
    CurrencyMismatch,
    Money,
    MoneyError,
    PrecisionError,
    UnknownCurrency,
    exponent,
)


@pytest.mark.parametrize(
    ("currency", "expected"),
    [("USD", 2), ("PAB", 2), ("JPY", 0), ("KWD", 3), ("CLF", 4), ("XCG", 2)],
)
def test_exponents_follow_iso_4217(currency: str, expected: int) -> None:
    assert exponent(currency) == expected


@pytest.mark.parametrize(("old", "new"), [("ANG", "XCG"), ("BGN", "EUR")])
def test_replaced_codes_are_refused_with_their_successor(old: str, new: str) -> None:
    with pytest.raises(UnknownCurrency, match=new):
        Money(100, old)


def test_unknown_currency_is_refused() -> None:
    with pytest.raises(UnknownCurrency):
        Money(100, "usd")


@pytest.mark.parametrize(
    ("text", "currency", "minor"),
    [("12.34", "USD", 1234), ("1500", "JPY", 1500), ("1.234", "KWD", 1234), ("-0.05", "PAB", -5)],
)
def test_parse_is_exact_in_minor_units(text: str, currency: str, minor: int) -> None:
    assert Money.parse(text, currency) == Money(minor, currency)


@pytest.mark.parametrize(("text", "currency"), [("12.345", "USD"), ("10.5", "JPY")])
def test_parse_refuses_more_places_than_the_currency_has(text: str, currency: str) -> None:
    with pytest.raises(PrecisionError):
        Money.parse(text, currency)


@pytest.mark.parametrize("text", ["1e3", "12,34", " 1.00", "NaN", "", "1."])
def test_parse_refuses_anything_but_plain_decimals(text: str) -> None:
    with pytest.raises(MoneyError):
        Money.parse(text, "USD")


def test_floats_are_refused_everywhere() -> None:
    with pytest.raises(TypeError):
        Money(12.5, "USD")  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        Money(True, "USD")
    with pytest.raises(TypeError):
        Money.from_decimal(0.1, "USD")  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        Money(100, "USD").multiply(0.07)  # type: ignore[arg-type]


def test_why_floats_are_refused() -> None:
    assert 0.1 + 0.2 != 0.3
    assert Money.parse("0.10", "USD") + Money.parse("0.20", "USD") == Money.parse("0.30", "USD")


def test_rounding_happens_only_when_named() -> None:
    assert Money.from_decimal(Decimal("2.675"), "USD", rounding=ROUND_HALF_UP).minor == 268
    # Banker's rounding (the default for derived amounts) sends halves to even.
    assert Money.from_decimal(Decimal("2.665"), "USD", rounding=ROUND_HALF_EVEN).minor == 266


def test_string_form_keeps_the_currency_scale() -> None:
    assert str(Money(1200, "USD")) == "12.00 USD"
    assert str(Money(5, "KWD")) == "0.005 KWD"
    assert str(Money(1500, "JPY")) == "1500 JPY"


def test_arithmetic_refuses_mixed_currencies() -> None:
    with pytest.raises(CurrencyMismatch):
        _ = Money(100, "USD") + Money(100, "PAB")
    with pytest.raises(CurrencyMismatch):
        _ = Money(100, "USD") < Money(100, "EUR")


def test_tax_is_computed_once_and_rounded_once() -> None:
    # A 7 % tax on 10.05 is 0.7035; rounding the result once gives 0.70.
    tax = Money.parse("10.05", "PAB").multiply(Decimal("0.07"))
    assert tax == Money.parse("0.70", "PAB")
    # A 5 % fee on 0.50 is 0.025; the default half-even rounding gives 0.02.
    assert Money.parse("0.50", "USD").multiply(Decimal("0.05")) == Money.parse("0.02", "USD")


def test_conversion_lands_in_the_target_currency_scale() -> None:
    usd = Money.parse("10.00", "USD")
    assert usd.convert(Decimal("156.123"), "JPY") == Money(1561, "JPY")
    assert usd.convert(Decimal("0.30712"), "KWD") == Money.parse("3.071", "KWD")
    with pytest.raises(MoneyError):
        usd.convert(Decimal(0), "EUR")


@pytest.mark.parametrize(
    ("minor", "weights", "expected"),
    [
        (100, [1, 1, 1], [34, 33, 33]),
        (5, [3, 7], [2, 3]),  # 1.5 and 3.5: the tie goes to the earlier part
        (-100, [1, 1, 1], [-34, -33, -33]),
        (2, [1, 0, 1], [1, 0, 1]),
        (1000, [70, 20, 10], [700, 200, 100]),
    ],
)
def test_allocation_never_creates_or_loses_a_minor_unit(
    minor: int, weights: list[int], expected: list[int]
) -> None:
    parts = Money(minor, "USD").allocate(weights)
    assert [part.minor for part in parts] == expected
    assert sum(part.minor for part in parts) == minor


def test_allocation_rejects_bad_weights() -> None:
    for weights in ([], [0, 0], [1, -1]):
        with pytest.raises(MoneyError):
            Money(100, "USD").allocate(weights)


def test_rounding_per_line_and_per_invoice_can_differ() -> None:
    # Three lines of 0.05 at 7 %: each line's tax (0.0035) rounds to 0.00, the
    # invoice's tax (0.0105) rounds to 0.01. The tax rule decides which is right.
    rate = Decimal("0.07")
    lines = [Money.parse("0.05", "PAB")] * 3
    per_line = sum((line.multiply(rate) for line in lines), Money.zero("PAB"))
    per_invoice = sum(lines, Money.zero("PAB")).multiply(rate)
    assert per_line == Money.parse("0.00", "PAB")
    assert per_invoice == Money.parse("0.01", "PAB")
