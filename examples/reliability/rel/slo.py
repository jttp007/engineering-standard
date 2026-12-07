"""Service level objectives, error budgets, and burn-rate alerts.

The alerting rules follow the multiwindow, multi-burn-rate method in the
Google SRE Workbook ("Alerting on SLOs"): page when the budget burns fast over
both a long and a short window, open a ticket when it burns slowly over days.
"""

from __future__ import annotations

import bisect
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum

HOUR = timedelta(hours=1)
MINUTE = timedelta(minutes=1)


def error_budget(slo: float) -> float:
    """Allowed fraction of bad events, for example 0.001 for a 99.9 % SLO."""
    if not 0 < slo < 1:
        raise ValueError("an SLO is a fraction strictly between 0 and 1")
    return 1 - slo


def burn_rate(bad: int, total: int, slo: float) -> float:
    """How fast the budget is being spent: 1.0 spends exactly the whole budget
    over the SLO period; 0 when there was no traffic."""
    if bad < 0 or total < 0 or bad > total:
        raise ValueError("need 0 <= bad <= total")
    if total == 0:
        return 0.0
    return (bad / total) / error_budget(slo)


def budget_consumed(rate: float, window: timedelta, period: timedelta) -> float:
    """Fraction of the period's budget spent by burning at ``rate`` for ``window``."""
    return rate * (window / period)


def budget_remaining(good: int, total: int, slo: float) -> float:
    """Fraction of the period's budget still unspent (negative when overspent)."""
    if total == 0:
        return 1.0
    return 1 - burn_rate(total - good, total, slo)


class Severity(StrEnum):
    NONE = "none"
    TICKET = "ticket"
    PAGE = "page"


@dataclass(frozen=True, slots=True)
class BurnRule:
    severity: Severity
    long_window: timedelta
    short_window: timedelta
    rate: float


# Workbook values for a 30-day period.
WORKBOOK_RULES = (
    BurnRule(Severity.PAGE, 1 * HOUR, 5 * MINUTE, 14.4),
    BurnRule(Severity.PAGE, 6 * HOUR, 30 * MINUTE, 6.0),
    BurnRule(Severity.TICKET, 72 * HOUR, 6 * HOUR, 1.0),
)


class RequestLog:
    """Per-minute good and total counts, as a metrics backend keeps them.

    Cumulative sums make every window an O(1) subtraction, the same trick a
    Prometheus counter and ``increase()`` rely on.
    """

    def __init__(self) -> None:
        self._good = [0]
        self._total = [0]

    def record_minute(self, good: int, total: int) -> None:
        if good < 0 or total < 0 or good > total:
            raise ValueError("need 0 <= good <= total")
        self._good.append(self._good[-1] + good)
        self._total.append(self._total[-1] + total)

    def window(self, length: timedelta) -> tuple[int, int]:
        """(bad, total) over the most recent ``length``, or all history if shorter."""
        minutes = int(length / MINUTE)
        if minutes < 1:
            raise ValueError("windows are at least one minute long")
        start = max(0, len(self._total) - 1 - minutes)
        total = self._total[-1] - self._total[start]
        good = self._good[-1] - self._good[start]
        return total - good, total


def evaluate(log: RequestLog, slo: float, rules: Sequence[BurnRule] = WORKBOOK_RULES) -> Severity:
    """Highest severity whose long and short windows both burn faster than its rate."""
    fired = Severity.NONE
    for rule in rules:
        long_rate = burn_rate(*log.window(rule.long_window), slo)
        short_rate = burn_rate(*log.window(rule.short_window), slo)
        if long_rate > rule.rate and short_rate > rule.rate:
            if rule.severity is Severity.PAGE:
                return Severity.PAGE
            fired = rule.severity
    return fired


# OpenTelemetry's recommended boundaries for http.server.request.duration (seconds).
OTEL_HTTP_BOUNDARIES = (0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.25, 0.5, 0.75, 1, 2.5, 5, 7.5, 10)


def fraction_within(boundaries: Sequence[float], counts: Sequence[int], threshold: float) -> float:
    """Share of requests at or below ``threshold`` from an explicit-bucket histogram.

    ``counts`` has one entry per bucket plus the overflow bucket. The answer is
    exact only when the threshold is a bucket boundary, so any other threshold
    is refused instead of being interpolated.
    """
    if len(counts) != len(boundaries) + 1:
        raise ValueError("counts needs one entry per boundary plus the overflow bucket")
    index = bisect.bisect_left(boundaries, threshold)
    if index == len(boundaries) or boundaries[index] != threshold:
        raise ValueError(f"{threshold}s is not a bucket boundary; the SLI would be a guess")
    total = sum(counts)
    if total == 0:
        return 1.0
    return sum(counts[: index + 1]) / total
