"""The Universal Scalability Law (Neil Gunther) and a fit from load-test results.

X(N) = lambda * N / (1 + sigma * (N - 1) + kappa * N * (N - 1))

``sigma`` is contention (work that must be serialized, as in Amdahl's law) and
``kappa`` is coherency (the cost of keeping workers consistent with each other,
which grows with every pair). Any ``kappa > 0`` means throughput peaks and then
falls: adding workers past the peak makes the system slower.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class USL:
    lam: float  # throughput of one worker
    sigma: float
    kappa: float

    def throughput(self, n: float) -> float:
        if n < 1:
            raise ValueError("at least one worker")
        return self.lam * n / (1 + self.sigma * (n - 1) + self.kappa * n * (n - 1))

    def peak(self) -> float:
        """Concurrency with the highest throughput; infinite without coherency cost."""
        if self.kappa == 0:
            return math.inf
        return math.sqrt((1 - self.sigma) / self.kappa)


def fit(points: Sequence[tuple[int, float]]) -> USL:
    """Fit sigma and kappa from (concurrency, throughput) measurements.

    Needs a measurement at concurrency 1 and at least two others. Dividing the
    model by its linear ideal gives (N / C(N) - 1) / (N - 1) = sigma + kappa * N,
    a straight line fitted by least squares, where C(N) = X(N) / X(1).
    """
    by_n = dict(points)
    if len(by_n) != len(points):
        raise ValueError("one measurement per concurrency level")
    if 1 not in by_n or len(by_n) < 3:
        raise ValueError("need throughput at concurrency 1 and at two or more other levels")
    if any(n < 1 or x <= 0 for n, x in points):
        raise ValueError("concurrency >= 1 and throughput > 0")
    lam = by_n[1]
    xs = [float(n) for n in by_n if n > 1]
    ys = [(n / (by_n[n] / lam) - 1) / (n - 1) for n in by_n if n > 1]
    mean_x = sum(xs) / len(xs)
    mean_y = sum(ys) / len(ys)
    spread = sum((x - mean_x) ** 2 for x in xs)
    kappa = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys, strict=True)) / spread
    sigma = mean_y - kappa * mean_x
    return USL(lam=lam, sigma=max(0.0, sigma), kappa=max(0.0, kappa))
