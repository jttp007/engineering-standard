"""Decide whether a benchmark changed, using the Mann-Whitney U test.

Benchmark timings are noisy and rarely normal, so the comparison is
non-parametric (as in Go's benchstat): rank all runs together and ask how
likely the observed separation would be if nothing had changed. A change must
also be large enough to matter, so a tiny but "significant" difference on a
quiet machine is not reported as a regression.
"""

from __future__ import annotations

import math
import statistics
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

MIN_RUNS = 10


class Verdict(StrEnum):
    NO_CHANGE = "no change"
    REGRESSION = "regression"
    IMPROVEMENT = "improvement"


@dataclass(frozen=True, slots=True)
class Comparison:
    verdict: Verdict
    p_value: float
    change: float  # relative change in the median, after vs before (0.1 = 10 % slower)


def u_statistic(xs: Sequence[float], ys: Sequence[float]) -> float:
    """Pairs where x > y, counting ties as one half."""
    pooled = sorted([(v, 0) for v in xs] + [(v, 1) for v in ys])
    ranks = [0.0] * len(pooled)
    i = 0
    while i < len(pooled):
        j = i
        while j + 1 < len(pooled) and pooled[j + 1][0] == pooled[i][0]:
            j += 1
        for k in range(i, j + 1):
            ranks[k] = (i + j) / 2 + 1  # average rank for ties
        i = j + 1
    rank_sum_x = sum(r for r, (_, group) in zip(ranks, pooled, strict=True) if group == 0)
    return rank_sum_x - len(xs) * (len(xs) + 1) / 2


def p_value(xs: Sequence[float], ys: Sequence[float]) -> float:
    """Two-sided p-value from the normal approximation with tie and continuity corrections."""
    n1, n2 = len(xs), len(ys)
    u = u_statistic(xs, ys)
    mean = n1 * n2 / 2
    counts: dict[float, int] = {}
    for v in [*xs, *ys]:
        counts[v] = counts.get(v, 0) + 1
    n = n1 + n2
    tie_term = sum(t**3 - t for t in counts.values()) / (n * (n - 1))
    variance = n1 * n2 / 12 * ((n + 1) - tie_term)
    if variance == 0:
        return 1.0
    z = (abs(u - mean) - 0.5) / math.sqrt(variance)
    return min(1.0, math.erfc(max(z, 0.0) / math.sqrt(2)))


def compare(
    before: Sequence[float],
    after: Sequence[float],
    *,
    alpha: float = 0.05,
    min_change: float = 0.02,
) -> Comparison:
    """Compare timings (lower is better). A change counts only if it is both
    statistically significant at ``alpha`` and at least ``min_change`` of the median."""
    if len(before) < MIN_RUNS or len(after) < MIN_RUNS:
        raise ValueError(f"need at least {MIN_RUNS} runs of each; more runs, not reruns")
    if not 0 < alpha < 1 or min_change < 0:
        raise ValueError("need 0 < alpha < 1 and min_change >= 0")
    base = statistics.median(before)
    change = (statistics.median(after) - base) / base
    p = p_value(after, before)
    if p >= alpha or abs(change) < min_change:
        return Comparison(Verdict.NO_CHANGE, p, change)
    return Comparison(Verdict.REGRESSION if change > 0 else Verdict.IMPROVEMENT, p, change)
