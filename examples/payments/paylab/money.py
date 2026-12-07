"""Money as whole minor units with an explicit currency.

Amounts are integers of the currency's minor unit (cents, fils, yen), so
adding, subtracting, and splitting are exact. Converting from decimal text is
exact or uses a rounding mode the caller names. Floats are refused because
most decimal amounts have no exact binary representation.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, Decimal

# Minor-unit exponents from the ISO 4217 list that SIX maintains for ISO.
# A production system loads the complete, current list (and tracks its
# amendments) instead of hard-coding it; this subset covers the tests.
EXPONENTS: dict[str, int] = {
    "BHD": 3,
    "BRL": 2,
    "CLF": 4,
    "CLP": 0,
    "COP": 2,
    "CRC": 2,
    "EUR": 2,
    "GBP": 2,
    "INR": 2,
    "ISK": 0,
    "JOD": 3,
    "JPY": 0,
    "KRW": 0,
    "KWD": 3,
    "MXN": 2,
    "PAB": 2,
    "TND": 3,
    "USD": 2,
    "XCG": 2,
}

# Codes that were replaced. Accepting them silently would book money in a
# currency that can no longer be settled.
REPLACED: dict[str, str] = {
    "ANG": "XCG",  # Caribbean guilder introduced 2025-03-31
    "BGN": "EUR",  # Bulgaria adopted the euro on 2026-01-01
    "ZWL": "ZWG",
}

_DECIMAL_TEXT = re.compile(r"-?\d+(\.\d+)?")


class MoneyError(ValueError):
    """Base class for money errors."""


class UnknownCurrency(MoneyError):
    """The currency code is not supported or has been replaced."""


class CurrencyMismatch(MoneyError):
    """Two amounts in different currencies were combined."""


class PrecisionError(MoneyError):
    """An amount has more decimal places than its currency allows."""


def exponent(currency: str) -> int:
    """Return the number of decimal places of the currency's minor unit."""
    if currency in REPLACED:
        raise UnknownCurrency(f"{currency} has been replaced by {REPLACED[currency]}")
    try:
        return EXPONENTS[currency]
    except KeyError:
        raise UnknownCurrency(f"unknown or unsupported currency: {currency!r}") from None


def _decimal(value: Decimal | str) -> Decimal:
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise MoneyError("amount must be finite")
        return value
    if isinstance(value, str):
        if not _DECIMAL_TEXT.fullmatch(value):
            raise MoneyError(f"not a plain decimal amount: {value!r}")
        return Decimal(value)
    raise TypeError("use Decimal or str for amounts, never float")


@dataclass(frozen=True, slots=True)
class Money:
    """An exact amount: ``minor`` units of ``currency``."""

    minor: int
    currency: str

    def __post_init__(self) -> None:
        # bool is a subclass of int, and a float here would already be inexact.
        if type(self.minor) is not int:
            raise TypeError("minor units must be an int")
        exponent(self.currency)

    @classmethod
    def zero(cls, currency: str) -> Money:
        return cls(0, currency)

    @classmethod
    def parse(cls, text: str, currency: str) -> Money:
        """Parse decimal text exactly; extra decimal places are an error, not rounded."""
        return cls.from_decimal(text, currency)

    @classmethod
    def from_decimal(
        cls, value: Decimal | str, currency: str, rounding: str | None = None
    ) -> Money:
        """Convert a decimal amount; round only when a rounding mode is given."""
        scaled = _decimal(value).scaleb(exponent(currency))
        if rounding is None:
            if scaled != scaled.to_integral_value():
                raise PrecisionError(
                    f"{value} has more decimal places than {currency} allows ({exponent(currency)})"
                )
            return cls(int(scaled), currency)
        return cls(int(scaled.quantize(Decimal(1), rounding=rounding)), currency)

    def to_decimal(self) -> Decimal:
        return Decimal(self.minor).scaleb(-exponent(self.currency))

    def __str__(self) -> str:
        return f"{self.to_decimal():f} {self.currency}"

    def _same_currency(self, other: Money) -> None:
        if other.currency != self.currency:
            raise CurrencyMismatch(
                f"cannot combine {self.currency} and {other.currency} without a conversion"
            )

    def __add__(self, other: Money) -> Money:
        self._same_currency(other)
        return Money(self.minor + other.minor, self.currency)

    def __sub__(self, other: Money) -> Money:
        self._same_currency(other)
        return Money(self.minor - other.minor, self.currency)

    def __neg__(self) -> Money:
        return Money(-self.minor, self.currency)

    def __lt__(self, other: Money) -> bool:
        self._same_currency(other)
        return self.minor < other.minor

    def __le__(self, other: Money) -> bool:
        self._same_currency(other)
        return self.minor <= other.minor

    def __gt__(self, other: Money) -> bool:
        self._same_currency(other)
        return self.minor > other.minor

    def __ge__(self, other: Money) -> bool:
        self._same_currency(other)
        return self.minor >= other.minor

    @property
    def is_positive(self) -> bool:
        return self.minor > 0

    def multiply(self, factor: Decimal, rounding: str = ROUND_HALF_EVEN) -> Money:
        """Scale by a rate (tax, fee, discount) and round once, with a named mode."""
        if not isinstance(factor, Decimal):
            raise TypeError("use a Decimal factor, never float")
        return Money.from_decimal(self.to_decimal() * factor, self.currency, rounding=rounding)

    def convert(self, rate: Decimal, to: str, rounding: str = ROUND_HALF_EVEN) -> Money:
        """Convert with ``rate`` units of ``to`` per one unit of this currency."""
        if not isinstance(rate, Decimal) or rate <= 0:
            raise MoneyError("rate must be a positive Decimal")
        return Money.from_decimal(self.to_decimal() * rate, to, rounding=rounding)

    def allocate(self, weights: Sequence[int]) -> list[Money]:
        """Split into parts proportional to ``weights``; the parts always add up exactly.

        Each part gets its floor share, then the leftover minor units go one at a
        time to the parts with the largest remainders (earlier parts win ties),
        so the result is deterministic and no unit is created or lost.
        """
        if not weights or any(type(w) is not int or w < 0 for w in weights):
            raise MoneyError("weights must be non-negative ints")
        total = sum(weights)
        if total == 0:
            raise MoneyError("weights must not all be zero")
        sign = -1 if self.minor < 0 else 1
        amount = abs(self.minor)
        shares = [amount * w // total for w in weights]
        remainders = [amount * w % total for w in weights]
        leftover = amount - sum(shares)
        for index in sorted(range(len(weights)), key=lambda i: (-remainders[i], i))[:leftover]:
            shares[index] += 1
        return [Money(sign * share, self.currency) for share in shares]
