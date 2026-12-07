import math

import pytest

from perf.queueing import (
    concurrency,
    instances_per_zone,
    mean_wait,
    probability_of_waiting,
    servers_needed,
    utilization,
    wait_quantile,
)


def test_littles_law() -> None:
    assert concurrency(arrival_rate=200, time_in_system=0.25) == 50  # requests in flight


def test_erlang_c_matches_the_published_value() -> None:
    # Three servers offered two erlangs: an arriving request queues with probability 4/9.
    assert probability_of_waiting(arrival_rate=2, service_rate=1, servers=3) == pytest.approx(4 / 9)


@pytest.mark.parametrize("rho", [0.1, 0.5, 0.9])
def test_a_single_server_makes_you_wait_as_often_as_it_is_busy(rho: float) -> None:
    assert probability_of_waiting(arrival_rate=rho, service_rate=1, servers=1) == pytest.approx(rho)


@pytest.mark.parametrize(("rho", "waits"), [(0.5, 1), (0.8, 4), (0.9, 9), (0.95, 19), (0.99, 99)])
def test_waiting_explodes_as_utilization_nears_one(rho: float, waits: float) -> None:
    # One server with a 100 ms service time: the mean wait is rho / (1 - rho) service times.
    service_time = 0.1
    wait = mean_wait(arrival_rate=rho / service_time, service_rate=1 / service_time, servers=1)
    assert wait / service_time == pytest.approx(waits)


@pytest.mark.parametrize("arrival_rate", [10, 11])
def test_arrivals_at_or_above_capacity_are_unstable(arrival_rate: float) -> None:
    with pytest.raises(ValueError, match="unstable"):
        mean_wait(arrival_rate=arrival_rate, service_rate=1, servers=10)


def test_one_shared_pool_beats_two_separate_ones_at_the_same_utilization() -> None:
    pooled = mean_wait(arrival_rate=16, service_rate=1, servers=20)
    split = mean_wait(arrival_rate=8, service_rate=1, servers=10)
    assert utilization(16, 1, 20) == utilization(8, 1, 10) == 0.8
    assert pooled < split / 3


@pytest.mark.parametrize("q", [0.9, 0.99, 0.999])
def test_wait_quantile_is_where_the_tail_probability_equals_one_minus_q(q: float) -> None:
    arrival_rate, service_rate, servers = 90.0, 10.0, 10
    t = wait_quantile(arrival_rate, service_rate, servers, q)
    tail = probability_of_waiting(arrival_rate, service_rate, servers) * math.exp(
        -(servers * service_rate - arrival_rate) * t
    )
    assert tail == pytest.approx(1 - q)


def test_wait_quantile_is_zero_when_most_requests_never_queue() -> None:
    assert wait_quantile(arrival_rate=1, service_rate=1, servers=10, q=0.9) == 0.0


def plan(spare: int = 1) -> int:
    # 1,000 requests per second at 20 ms each; p99 queueing under 5 ms; at most 80 % busy.
    return servers_needed(
        arrival_rate=1000.0, service_rate=50.0, max_wait=0.005, q=0.99, spare=spare
    )


def test_servers_needed_meets_the_target_with_one_spare() -> None:
    working = plan() - 1
    assert utilization(1000, 50, working) < 0.8
    assert wait_quantile(1000, 50, working, 0.99) <= 0.005
    fewer = working - 1
    assert wait_quantile(1000, 50, fewer, 0.99) > 0.005 or utilization(1000, 50, fewer) >= 0.8
    assert plan(spare=0) == working
    assert plan(spare=2) == working + 2


def test_headroom_limit_applies_even_when_waits_are_short() -> None:
    # A generous wait target alone would allow 21 servers at 95 % busy; the 80 % limit needs 26.
    servers = servers_needed(arrival_rate=1000, service_rate=50, max_wait=10.0, q=0.5, spare=0)
    assert servers == 26  # 25 servers would be exactly 80 % busy
    assert utilization(1000, 50, servers) < 0.8


def test_zone_loss_planning_for_the_worked_example() -> None:
    # The plan above needs 28 working servers; at 4 workers per instance over three zones,
    # the two zones left after losing one must still provide all 28.
    working = plan(spare=0)
    assert working == 28
    per_zone = instances_per_zone(working, workers_per_instance=4, zones=3)
    assert per_zone == 4  # 12 instances in total, 48 workers, 32 of them after a zone loss
    assert 2 * per_zone * 4 >= working
    assert instances_per_zone(working, workers_per_instance=4, zones=3, zones_lost=0) == 3


def test_more_zones_need_less_spare_capacity() -> None:
    totals = {z: z * instances_per_zone(60, workers_per_instance=4, zones=z) for z in (2, 3, 4, 6)}
    assert totals == {2: 30, 3: 24, 4: 20, 6: 18}  # 15 instances needed; spares shrink


def test_zone_loss_planning_refuses_impossible_layouts() -> None:
    with pytest.raises(ValueError, match="no zone would survive"):
        instances_per_zone(10, workers_per_instance=2, zones=1)
    with pytest.raises(ValueError, match="need workers"):
        instances_per_zone(0, workers_per_instance=2, zones=3)


@pytest.mark.parametrize(
    "bad",
    [
        {"max_wait": -1.0},
        {"max_utilization": 1.0},
        {"max_utilization": 0.0},
        {"spare": -1},
    ],
)
def test_servers_needed_refuses_bad_targets(bad: dict[str, float]) -> None:
    plan: dict[str, float] = {"max_wait": 0.01, "max_utilization": 0.8, "spare": 1} | bad
    with pytest.raises(ValueError, match="need"):
        servers_needed(
            arrival_rate=100,
            service_rate=10,
            q=0.99,
            max_wait=plan["max_wait"],
            max_utilization=plan["max_utilization"],
            spare=int(plan["spare"]),
        )


def test_refuses_impossible_rates_and_quantiles() -> None:
    with pytest.raises(ValueError, match="not negative"):
        concurrency(-1, 1)
    with pytest.raises(ValueError, match="servers >= 1"):
        utilization(1, 1, 0)
    with pytest.raises(ValueError, match="strictly between"):
        wait_quantile(1, 1, 2, 1.0)
