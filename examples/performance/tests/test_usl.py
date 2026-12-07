import math
import random

import pytest

from perf.usl import USL, fit

TRUE = USL(lam=1000.0, sigma=0.05, kappa=0.001)
LEVELS = (1, 2, 4, 8, 16, 32, 64)


def test_fit_recovers_the_parameters_from_exact_measurements() -> None:
    model = fit([(n, TRUE.throughput(n)) for n in LEVELS])
    assert model.lam == TRUE.lam
    assert model.sigma == pytest.approx(TRUE.sigma)
    assert model.kappa == pytest.approx(TRUE.kappa)
    assert model.peak() == pytest.approx(math.sqrt(0.95 / 0.001))  # about 31 workers


def test_past_the_peak_more_workers_mean_less_throughput() -> None:
    assert TRUE.throughput(64) < TRUE.throughput(32)
    best = max(range(1, 200), key=TRUE.throughput)
    assert abs(best - TRUE.peak()) < 1


def test_contention_alone_levels_off_at_one_over_sigma() -> None:
    amdahl = USL(lam=1000.0, sigma=0.05, kappa=0.0)
    assert amdahl.peak() == math.inf
    ceiling = amdahl.lam / amdahl.sigma  # 20 times one worker, however many are added
    assert 0.99 * ceiling < amdahl.throughput(1_000_000) < ceiling


def test_linear_scaling_fits_to_zero_costs() -> None:
    model = fit([(n, 500.0 * n) for n in (1, 2, 4, 8)])
    assert model.sigma == pytest.approx(0.0, abs=1e-12)
    assert model.kappa == pytest.approx(0.0, abs=1e-12)


def test_noisy_measurements_still_locate_the_peak() -> None:
    rng = random.Random(7)
    noisy = [(n, TRUE.throughput(n) * rng.uniform(0.98, 1.02)) for n in LEVELS]
    assert fit(noisy).peak() == pytest.approx(TRUE.peak(), rel=0.2)


@pytest.mark.parametrize(
    "points",
    [
        [(2, 1900.0), (4, 3400.0), (8, 5700.0)],  # no single-worker baseline
        [(1, 1000.0), (2, 1900.0)],  # too few levels
        [(1, 1000.0), (2, 1900.0), (2, 1950.0), (4, 3400.0)],  # repeated level
        [(1, 1000.0), (2, 0.0), (4, 3400.0)],  # no throughput
    ],
)
def test_fit_refuses_unusable_measurements(points: list[tuple[int, float]]) -> None:
    with pytest.raises(ValueError, match="concurrency"):
        fit(points)


def test_throughput_needs_at_least_one_worker() -> None:
    with pytest.raises(ValueError, match="one worker"):
        TRUE.throughput(0)
