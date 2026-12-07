from collections.abc import Callable

import pytest

from rel.simulation import Policy, Stats, simulate

# Ten workers at 100 ms each: capacity is 100 requests per second; clients wait 1 s.
CAPACITY = 100.0
# Queue no deeper than the capacity times the time a request can afford to wait: 100/s * 0.5 s.
QUEUE = 50


def run(
    rate: float,
    policy: Policy,
    *,
    max_queue: int = QUEUE,
    service_time: float = 0.1,
    workers: int = 10,
    timeout: float = 1.0,
    duration: float = 60.0,
) -> Stats:
    return simulate(
        arrival_rate=rate,
        service_time=service_time,
        workers=workers,
        timeout=timeout,
        duration=duration,
        policy=policy,
        max_queue=max_queue,
    )


@pytest.mark.parametrize("policy", list(Policy))
def test_below_capacity_every_policy_serves_everything_on_time(policy: Policy) -> None:
    stats = run(0.9 * CAPACITY, policy)
    assert stats.offered == stats.served == stats.good == 5400
    assert stats.rejected == stats.dropped == stats.wasted == 0
    assert stats.goodput == pytest.approx(90.0)


def test_without_shedding_overload_collapses_goodput_while_the_server_stays_busy() -> None:
    stats = run(2 * CAPACITY, Policy.NONE)
    assert stats.served == stats.offered == 12_000  # every request got a response...
    assert stats.goodput < 0.05 * CAPACITY  # ...but almost all of them too late
    assert stats.wasted > 0.98 * stats.served


def test_without_shedding_more_load_means_less_goodput() -> None:
    goodputs = [run(rate, Policy.NONE).goodput for rate in (110, 150, 200, 400)]
    assert goodputs == sorted(goodputs, reverse=True)
    assert goodputs[0] < 0.2 * CAPACITY  # even 10 % over capacity is enough to collapse


@pytest.mark.parametrize("policy", [Policy.BOUNDED_QUEUE, Policy.DROP_EXPIRED])
@pytest.mark.parametrize("load", [1.1, 2, 4])
def test_shedding_keeps_goodput_near_capacity(policy: Policy, load: float) -> None:
    stats = run(load * CAPACITY, policy)
    assert stats.goodput >= 0.97 * CAPACITY
    assert stats.wasted == 0
    assert stats.rejected + stats.dropped + stats.served == stats.offered


def test_bounded_queue_rejects_on_arrival_and_drop_expired_drops_queued_work() -> None:
    bounded = run(2 * CAPACITY, Policy.BOUNDED_QUEUE)
    expired = run(2 * CAPACITY, Policy.DROP_EXPIRED)
    assert bounded.rejected > 0
    assert bounded.dropped == 0
    assert expired.dropped > 0
    assert expired.rejected == 0


def test_a_queue_deeper_than_the_timeout_allows_wastes_work() -> None:
    deep = run(2 * CAPACITY, Policy.BOUNDED_QUEUE, max_queue=500)
    assert deep.wasted > 0.9 * deep.served  # 5 s of queue in front of a 1 s timeout


@pytest.mark.parametrize(
    "call",
    [
        lambda: run(0.0, Policy.NONE),
        lambda: run(10.0, Policy.NONE, service_time=0.0),
        lambda: run(10.0, Policy.NONE, workers=0),
        lambda: run(10.0, Policy.NONE, timeout=-1.0),
        lambda: run(10.0, Policy.NONE, duration=0.0),
    ],
    ids=["arrival_rate", "service_time", "workers", "timeout", "duration"],
)
def test_simulation_refuses_non_positive_parameters(call: Callable[[], Stats]) -> None:
    with pytest.raises(ValueError, match="positive"):
        call()


def test_bounded_queue_needs_a_size() -> None:
    with pytest.raises(ValueError, match="max_queue"):
        run(10.0, Policy.BOUNDED_QUEUE, max_queue=0)
