import math

import pytest

from perf.loadgen import MeasureFrom, Run, Stall, constant_rate

SERVICE = 0.001  # 1 ms
# 100 requests per second for 100 s over one connection; the server stalls for 1 s at 50 s.


def percentile(run: Run, q: float) -> float:
    ordered = sorted(run.latencies)
    return ordered[math.floor(q * (len(ordered) - 1))]


def run(measure_from: MeasureFrom, stalls: list[Stall] | None = None) -> Run:
    return constant_rate(
        rate=100.0,
        duration=100.0,
        service_time=SERVICE,
        stalls=[Stall(50, 51)] if stalls is None else stalls,
        measure_from=measure_from,
    )


@pytest.mark.parametrize("measure_from", list(MeasureFrom))
def test_without_stalls_both_measurements_agree(measure_from: MeasureFrom) -> None:
    result = run(measure_from, stalls=[])
    assert len(result.latencies) == 10_000
    assert result.late_sends == 0
    assert max(result.latencies) == pytest.approx(SERVICE)


def test_measuring_from_the_send_time_hides_a_one_second_stall() -> None:
    result = run(MeasureFrom.SEND)
    assert percentile(result, 0.999) == pytest.approx(SERVICE)  # the 99.9th looks perfect
    assert sum(latency > 0.1 for latency in result.latencies) == 1  # one slow sample
    assert max(result.latencies) == pytest.approx(1.0 + SERVICE)


def test_measuring_from_the_schedule_shows_what_users_saw() -> None:
    result = run(MeasureFrom.SCHEDULE)
    slow = sum(latency > 0.1 for latency in result.latencies)
    assert 95 <= slow <= 105  # about 0.9 s of requests that were due during the stall
    assert percentile(result, 0.99) >= 0.1
    assert percentile(result, 0.999) >= 0.9


def test_the_corrected_p99_is_a_hundred_times_the_uncorrected_one() -> None:
    hidden = percentile(run(MeasureFrom.SEND), 0.99)
    shown = percentile(run(MeasureFrom.SCHEDULE), 0.99)
    assert shown / hidden >= 100


def test_a_generator_that_falls_behind_says_so() -> None:
    result = run(MeasureFrom.SEND)
    assert result.late_sends > 100  # the run did not achieve its target rate


def test_a_stall_stretches_work_already_in_progress() -> None:
    result = constant_rate(
        rate=1.0,
        duration=1.0,
        service_time=0.5,
        stalls=[Stall(0.25, 0.75)],
        measure_from=MeasureFrom.SCHEDULE,
    )
    assert result.latencies == pytest.approx((1.0,))


@pytest.mark.parametrize("field", ["rate", "duration", "service_time"])
def test_refuses_non_positive_parameters(field: str) -> None:
    values = {"rate": 10.0, "duration": 1.0, "service_time": 0.01} | {field: 0.0}
    with pytest.raises(ValueError, match="positive"):
        constant_rate(
            rate=values["rate"],
            duration=values["duration"],
            service_time=values["service_time"],
            measure_from=MeasureFrom.SEND,
        )
