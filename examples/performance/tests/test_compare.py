import itertools
import random

import pytest

from perf.compare import Verdict, compare, p_value, u_statistic


def runs(median: float, seed: int, n: int = 20, noise: float = 0.03) -> list[float]:
    rng = random.Random(seed)
    return [median * (1 + rng.uniform(-noise, noise)) for _ in range(n)]


def test_u_statistic_counts_pairs_with_ties_as_halves() -> None:
    rng = random.Random(3)
    xs = [rng.randint(1, 6) for _ in range(15)]
    ys = [rng.randint(1, 6) for _ in range(12)]
    pairs = sum(1.0 if x > y else 0.5 if x == y else 0.0 for x, y in itertools.product(xs, ys))
    assert u_statistic(xs, ys) == pairs


def test_p_value_of_a_hand_computed_case() -> None:
    # U = 0, mean 4.5, variance 3 * 3 * 7 / 12 = 5.25, z = (4.5 - 0.5) / sqrt(5.25) = 1.7457.
    assert p_value([1, 2, 3], [4, 5, 6]) == pytest.approx(0.0809, abs=1e-4)
    assert p_value([4, 5, 6], [1, 2, 3]) == pytest.approx(0.0809, abs=1e-4)


# Reference values from SciPy 1.18.1:
# mannwhitneyu(xs, ys, method="asymptotic", use_continuity=True).
SLOW_BEFORE = [96.3, 101.1, 103.0, 98.5, 96.0, 99.8, 101.4, 103.3, 96.4, 96.1, 102.1]
SLOW_BEFORE += [101.4, 104.6, 102.9, 99.7, 99.2, 107.7, 99.1, 97.6, 96.6]
SLOW_AFTER = [103.3, 103.4, 102.0, 102.8, 103.8, 105.1, 106.3, 103.6, 97.6, 105.1, 98.7]
SLOW_AFTER += [102.5, 98.6, 103.0, 100.7, 103.6, 112.9, 102.9, 105.5, 99.0]
SCIPY_CASES = [
    ([1, 1, 2, 2, 2, 3, 5], [2, 3, 3, 4, 4, 4, 5, 6], 10.0, 0.039170166029983945),
    (SLOW_BEFORE, SLOW_AFTER, 101.0, 0.007691760752295451),
]


@pytest.mark.parametrize(("xs", "ys", "u", "p"), SCIPY_CASES)
def test_matches_scipy_including_ties(xs: list[float], ys: list[float], u: float, p: float) -> None:
    assert u_statistic(xs, ys) == u
    assert p_value(xs, ys) == pytest.approx(p, rel=1e-9)


def test_same_code_measured_twice_is_no_change() -> None:
    result = compare(runs(100.0, seed=1), runs(100.0, seed=2))
    assert result.verdict is Verdict.NO_CHANGE
    assert result.p_value > 0.05


def test_ten_percent_slower_is_a_regression_and_faster_an_improvement() -> None:
    slower = compare(runs(100.0, seed=1), runs(110.0, seed=2))
    assert slower.verdict is Verdict.REGRESSION
    assert slower.change == pytest.approx(0.10, abs=0.02)
    assert slower.p_value < 0.001
    faster = compare(runs(100.0, seed=1), runs(90.0, seed=2))
    assert faster.verdict is Verdict.IMPROVEMENT


def test_a_significant_but_tiny_change_is_not_reported() -> None:
    before, after = runs(100.0, seed=1, noise=0.001), runs(101.0, seed=2, noise=0.001)
    result = compare(before, after)
    assert result.p_value < 0.05  # real, on a very quiet machine...
    assert result.verdict is Verdict.NO_CHANGE  # ...but below the 2 % that matters
    assert compare(before, after, min_change=0.005).verdict is Verdict.REGRESSION


def test_one_outlier_does_not_decide_the_result() -> None:
    before = runs(100.0, seed=1)
    after = [*runs(100.0, seed=2)[:-1], 1000.0]  # one run hit a noisy neighbour
    assert sum(after) / len(after) > 1.4 * sum(before) / len(before)  # the mean says 45 % slower
    assert compare(before, after).verdict is Verdict.NO_CHANGE


def test_a_large_difference_in_noisy_runs_is_not_yet_a_change() -> None:
    result = compare(runs(100.0, seed=1, noise=0.3), runs(105.0, seed=2, noise=0.3))
    assert result.change > 0.10  # the medians differ by over 10 %...
    assert result.p_value > 0.05  # ...but runs this noisy often do
    assert result.verdict is Verdict.NO_CHANGE


def test_the_median_not_the_mean_decides_the_direction() -> None:
    before = runs(100.0, seed=1)
    after = [*runs(95.0, seed=2)[:-1], 1000.0]  # faster, apart from one disturbed run
    assert sum(after) / len(after) > sum(before) / len(before)
    result = compare(before, after)
    assert result.verdict is Verdict.IMPROVEMENT
    assert result.change == pytest.approx(-0.05, abs=0.02)


def test_identical_runs_are_no_change() -> None:
    result = compare([5.0] * 10, [5.0] * 10)
    assert (result.verdict, result.p_value, result.change) == (Verdict.NO_CHANGE, 1.0, 0.0)


def test_too_few_runs_are_refused() -> None:
    with pytest.raises(ValueError, match="at least 10 runs"):
        compare(runs(100.0, seed=1, n=9), runs(100.0, seed=2))


@pytest.mark.parametrize(("alpha", "min_change"), [(0.0, 0.02), (1.0, 0.02), (0.05, -0.1)])
def test_refuses_bad_thresholds(alpha: float, min_change: float) -> None:
    with pytest.raises(ValueError, match="alpha"):
        compare(runs(1.0, 1), runs(1.0, 2), alpha=alpha, min_change=min_change)
