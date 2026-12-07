import math
import random

import pytest

from perf.histogram import LogHistogram

QUANTILES = (0.5, 0.9, 0.99, 0.999)


def exact(values: list[float], q: float) -> float:
    ordered = sorted(values)
    return ordered[math.floor(q * (len(ordered) - 1))]


def latencies(seed: int, n: int = 10_000) -> list[float]:
    rng = random.Random(seed)
    return [rng.lognormvariate(-4, 1) for _ in range(n)]  # median about 18 ms, long tail


@pytest.mark.parametrize("accuracy", [0.01, 0.05])
def test_quantiles_are_within_the_relative_accuracy(accuracy: float) -> None:
    values = latencies(seed=1)
    histogram = LogHistogram(accuracy)
    histogram.record_all(values)
    for q in QUANTILES:
        truth = exact(values, q)
        assert abs(histogram.quantile(q) - truth) <= accuracy * truth


def test_merging_histograms_gives_the_histogram_of_all_values() -> None:
    a, b = latencies(seed=2, n=3000), latencies(seed=3, n=7000)
    merged, separate_a, separate_b = LogHistogram(), LogHistogram(), LogHistogram()
    merged.record_all(a + b)
    separate_a.record_all(a)
    separate_b.record_all(b)
    separate_a.merge(separate_b)
    assert separate_a.count == merged.count == 10_000
    assert (separate_a.min, separate_a.max) == (merged.min, merged.max)
    for q in QUANTILES:
        assert separate_a.quantile(q) == merged.quantile(q)
        truth = exact(a + b, q)
        assert abs(separate_a.quantile(q) - truth) <= 0.01 * truth


def test_merging_keeps_zeros() -> None:
    cached, computed = LogHistogram(), LogHistogram()
    cached.record(0.0, count=60)  # answered from memory within the clock's resolution
    computed.record(0.5, count=40)
    computed.merge(cached)
    assert computed.count == 100
    assert computed.quantile(0.5) == 0.0
    assert computed.quantile(0.9) == pytest.approx(0.5, rel=0.01)


def test_averaging_percentiles_reports_a_latency_nobody_had() -> None:
    fast, slow = LogHistogram(), LogHistogram()
    fast.record(0.010, count=1000)
    slow.record(0.010, count=950)
    slow.record(2.0, count=50)
    averaged = (fast.quantile(0.99) + slow.quantile(0.99)) / 2
    fast.merge(slow)
    assert fast.quantile(0.99) == pytest.approx(2.0, rel=0.01)  # 2.5 % of all requests took 2 s
    assert averaged == pytest.approx(1.005, rel=0.01)  # no request took about 1 s


def test_zeros_are_counted_exactly() -> None:
    histogram = LogHistogram()
    histogram.record(0.0, count=90)
    histogram.record(0.5, count=10)
    assert histogram.quantile(0.5) == 0.0
    assert histogram.quantile(0.95) == pytest.approx(0.5, rel=0.01)


def test_reported_values_stay_within_what_was_observed() -> None:
    histogram = LogHistogram(0.05)
    histogram.record(0.0123)
    assert histogram.quantile(0) == histogram.quantile(1) == 0.0123


@pytest.mark.parametrize("value", [-0.001, math.nan, math.inf])
def test_impossible_latencies_are_refused(value: float) -> None:
    with pytest.raises(ValueError, match="finite"):
        LogHistogram().record(value)


def test_refuses_bad_counts_accuracies_and_quantiles() -> None:
    with pytest.raises(ValueError, match="count"):
        LogHistogram().record(0.1, count=0)
    for accuracy in (0.0, 1.0):
        with pytest.raises(ValueError, match="relative accuracy"):
            LogHistogram(accuracy)
    histogram = LogHistogram()
    with pytest.raises(ValueError, match="no values"):
        histogram.quantile(0.5)
    histogram.record(0.1)
    with pytest.raises(ValueError, match="between 0 and 1"):
        histogram.quantile(1.5)


def test_only_matching_layouts_merge() -> None:
    with pytest.raises(ValueError, match="same layout"):
        LogHistogram(0.01).merge(LogHistogram(0.02))
