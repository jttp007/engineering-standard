"""A latency histogram with logarithmic buckets and a guaranteed relative error.

Bucket ``i`` holds values in ``(gamma**(i-1), gamma**i]`` with
``gamma = (1 + a) / (1 - a)``; reporting ``2 * gamma**i / (gamma + 1)`` for any
value in the bucket is within a relative error ``a`` of it. This is the
construction used by DDSketch; HdrHistogram and Prometheus native histograms
use related log-linear and exponential layouts. Unlike precomputed
percentiles, two histograms with the same layout merge exactly.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable


class LogHistogram:
    def __init__(self, relative_accuracy: float = 0.01) -> None:
        if not 0 < relative_accuracy < 1:
            raise ValueError("relative accuracy is a fraction strictly between 0 and 1")
        self.relative_accuracy = relative_accuracy
        self._gamma = (1 + relative_accuracy) / (1 - relative_accuracy)
        self._log_gamma = math.log(self._gamma)
        self._buckets: Counter[int] = Counter()
        self._zeros = 0
        self.count = 0
        self.min = math.inf
        self.max = -math.inf

    def _index(self, value: float) -> int:
        return math.ceil(math.log(value) / self._log_gamma)

    def _representative(self, index: int) -> float:
        return 2 * self._gamma**index / (self._gamma + 1)

    def record(self, value: float, count: int = 1) -> None:
        if not math.isfinite(value) or value < 0:
            raise ValueError("latencies are finite and not negative")
        if count < 1:
            raise ValueError("count must be at least 1")
        if value == 0:
            self._zeros += count
        else:
            self._buckets[self._index(value)] += count
        self.count += count
        self.min = min(self.min, value)
        self.max = max(self.max, value)

    def record_all(self, values: Iterable[float]) -> None:
        for value in values:
            self.record(value)

    def merge(self, other: LogHistogram) -> None:
        """Add another histogram's counts: exact, because the bucket layouts match."""
        if other.relative_accuracy != self.relative_accuracy:
            raise ValueError("only histograms with the same layout can be merged")
        self._buckets.update(other._buckets)
        self._zeros += other._zeros
        self.count += other.count
        self.min = min(self.min, other.min)
        self.max = max(self.max, other.max)

    def quantile(self, q: float) -> float:
        """The value at rank ``floor(q * (count - 1))``, within the relative accuracy."""
        if not 0 <= q <= 1:
            raise ValueError("a quantile is between 0 and 1")
        if self.count == 0:
            raise ValueError("no values recorded")
        rank = math.floor(q * (self.count - 1))
        if rank < self._zeros:
            return 0.0
        seen = self._zeros
        for index in sorted(self._buckets):
            seen += self._buckets[index]
            if seen > rank:
                # Never report beyond what was actually observed.
                return min(max(self._representative(index), self.min), self.max)
        raise AssertionError("unreachable: counts add up to the total")  # pragma: no cover
