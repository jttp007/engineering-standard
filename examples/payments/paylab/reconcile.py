"""Reconcile internal payment records with a provider's settlement report."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from paylab.money import CurrencyMismatch, Money


@dataclass(frozen=True, slots=True)
class SettlementLine:
    """One report line: a charge (positive gross) or refund (negative gross) and its fee."""

    reference: str
    gross: Money
    fee: Money


@dataclass(frozen=True, slots=True)
class Mismatch:
    reference: str
    ours: Money
    provider: Money


@dataclass(frozen=True, slots=True)
class Report:
    matched: tuple[str, ...]
    mismatched: tuple[Mismatch, ...]
    missing_internally: tuple[str, ...]  # the provider moved money we have no record of
    missing_at_provider: tuple[str, ...]  # we expect money the provider did not report
    duplicated: tuple[str, ...]  # the same reference appears twice in the report

    @property
    def clean(self) -> bool:
        return not (
            self.mismatched
            or self.missing_internally
            or self.missing_at_provider
            or self.duplicated
        )


def reconcile(internal: Mapping[str, Money], lines: Sequence[SettlementLine]) -> Report:
    """Match by provider reference and compare gross amounts exactly.

    Every difference is reported; none is "close enough". Items expected but
    not yet settled are reported as missing, and the caller decides whether
    they are still inside the settlement window or need investigation.
    """
    counts = Counter(line.reference for line in lines)
    duplicated = tuple(sorted(ref for ref, count in counts.items() if count > 1))
    reported = {line.reference: line.gross for line in lines}
    matched: list[str] = []
    mismatched: list[Mismatch] = []
    for reference in sorted(reported.keys() & internal.keys()):
        if reported[reference] == internal[reference]:
            matched.append(reference)
        else:
            mismatched.append(Mismatch(reference, internal[reference], reported[reference]))
    return Report(
        matched=tuple(matched),
        mismatched=tuple(mismatched),
        missing_internally=tuple(sorted(reported.keys() - internal.keys())),
        missing_at_provider=tuple(sorted(internal.keys() - reported.keys())),
        duplicated=duplicated,
    )


def net_settlement(lines: Sequence[SettlementLine], currency: str) -> Money:
    """Gross minus fees; must equal the payout the bank account received."""
    total = Money.zero(currency)
    for line in lines:
        if line.gross.currency != currency or line.fee.currency != currency:
            raise CurrencyMismatch(f"line {line.reference} is not in {currency}")
        total = total + line.gross - line.fee
    return total
