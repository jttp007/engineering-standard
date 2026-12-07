import asyncio
import time
from collections.abc import Awaitable, Callable

import pytest

from rel.overload import (
    AdmissionController,
    BreakerOpen,
    BreakerState,
    CircuitBreaker,
    Deadline,
    DeadlineExceeded,
    Rejected,
)


def state(breaker: CircuitBreaker) -> BreakerState:
    """Read the state through a call so the type checker does not pin it across awaits."""
    return breaker.state


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


# --- Deadlines -----------------------------------------------------------------------------


def test_deadline_counts_down_and_reserves_time_for_the_reply() -> None:
    clock = FakeClock()
    deadline = Deadline.after(2.0, clock)
    assert deadline.remaining() == pytest.approx(2.0)
    clock.now += 1.5
    assert deadline.remaining() == pytest.approx(0.5)
    assert deadline.budget_for_call(reserve=0.2) == pytest.approx(0.3)
    assert not deadline.expired
    deadline.check()


def test_deadline_refuses_a_call_that_cannot_finish_in_time() -> None:
    clock = FakeClock()
    deadline = Deadline.after(1.0, clock)
    clock.now += 0.95  # 50 ms left, but the reply needs 100 ms
    with pytest.raises(DeadlineExceeded, match="not enough time"):
        deadline.budget_for_call(reserve=0.1)


def test_expired_deadline_has_no_time_left() -> None:
    clock = FakeClock()
    deadline = Deadline.after(1.0, clock)
    clock.now += 5
    assert deadline.remaining() == 0.0
    assert deadline.expired
    with pytest.raises(DeadlineExceeded):
        deadline.check()


# --- Admission control ---------------------------------------------------------------------


def blocked_until(gate: asyncio.Event, result: str = "done") -> Callable[[], Awaitable[str]]:
    async def work() -> str:
        await gate.wait()
        return result

    return work


async def instant() -> str:
    return "done"


def test_full_queue_rejects_immediately_and_queued_work_runs_later() -> None:
    async def scenario() -> None:
        admission = AdmissionController(max_concurrent=2, max_queue=1, max_wait=5.0)
        gate = asyncio.Event()
        running = [asyncio.create_task(admission.run(blocked_until(gate))) for _ in range(3)]
        await asyncio.sleep(0.01)  # two run, one waits
        started = time.monotonic()
        with pytest.raises(Rejected, match="queue full"):
            await admission.run(instant)
        assert time.monotonic() - started < 0.1  # rejected without waiting
        gate.set()
        assert await asyncio.gather(*running) == ["done"] * 3
        assert (admission.rejected, admission.timed_out) == (1, 0)
        assert await admission.run(instant) == "done"  # all slots came back

    asyncio.run(scenario())


def test_no_queue_rejects_as_soon_as_every_slot_is_busy() -> None:
    async def scenario() -> None:
        admission = AdmissionController(max_concurrent=1, max_queue=0, max_wait=5.0)
        gate = asyncio.Event()
        busy = asyncio.create_task(admission.run(blocked_until(gate)))
        await asyncio.sleep(0.01)
        with pytest.raises(Rejected, match="queue full"):
            await admission.run(instant)
        gate.set()
        await busy

    asyncio.run(scenario())


def test_waiting_longer_than_max_wait_is_rejected_and_frees_the_queue_place() -> None:
    async def scenario() -> None:
        admission = AdmissionController(max_concurrent=1, max_queue=1, max_wait=0.05)
        gate = asyncio.Event()
        busy = asyncio.create_task(admission.run(blocked_until(gate)))
        await asyncio.sleep(0.01)
        for _ in range(2):  # the second waiter gets the place the first one left
            with pytest.raises(Rejected, match="waited too long"):
                await admission.run(instant)
        assert (admission.rejected, admission.timed_out) == (0, 2)
        gate.set()
        await busy
        assert await admission.run(instant) == "done"  # the timed-out waiters left no slot behind

    asyncio.run(scenario())


def test_a_short_deadline_caps_the_wait() -> None:
    async def scenario() -> None:
        admission = AdmissionController(max_concurrent=1, max_queue=5, max_wait=30.0)
        gate = asyncio.Event()
        busy = asyncio.create_task(admission.run(blocked_until(gate)))
        await asyncio.sleep(0.01)
        started = time.monotonic()
        with pytest.raises(Rejected):
            await admission.run(instant, Deadline.after(0.05))
        assert time.monotonic() - started < 1.0
        gate.set()
        await busy

    asyncio.run(scenario())


def test_work_whose_deadline_passed_is_never_started() -> None:
    async def scenario() -> None:
        clock = FakeClock()
        deadline = Deadline.after(1.0, clock)
        clock.now += 2
        calls = 0

        async def work() -> str:
            nonlocal calls
            calls += 1
            return "done"

        admission = AdmissionController(max_concurrent=1, max_queue=0, max_wait=1.0)
        with pytest.raises(DeadlineExceeded):
            await admission.run(work, deadline)
        assert calls == 0
        assert await admission.run(work) == "done"  # the slot was released

    asyncio.run(scenario())


def test_a_failing_job_releases_its_slot() -> None:
    async def scenario() -> None:
        admission = AdmissionController(max_concurrent=1, max_queue=0, max_wait=1.0)

        async def fails() -> str:
            raise RuntimeError("boom")

        with pytest.raises(RuntimeError):
            await admission.run(fails)
        assert await admission.run(instant) == "done"

    asyncio.run(scenario())


@pytest.mark.parametrize(("concurrent", "queue", "wait"), [(0, 1, 1.0), (1, -1, 1.0), (1, 1, 0.0)])
def test_admission_limits_must_make_sense(concurrent: int, queue: int, wait: float) -> None:
    with pytest.raises(ValueError, match="max_concurrent"):
        AdmissionController(concurrent, queue, wait)


# --- Circuit breaker -----------------------------------------------------------------------


class Dependency:
    """A downstream call that fails while ``healthy`` is false and counts its calls."""

    def __init__(self, error: type[Exception] = ConnectionError) -> None:
        self.healthy = True
        self.calls = 0
        self.error = error

    async def __call__(self) -> str:
        self.calls += 1
        if not self.healthy:
            raise self.error("dependency down")
        return "ok"


async def fail_times(breaker: CircuitBreaker, dependency: Dependency, times: int) -> None:
    for _ in range(times):
        with pytest.raises(ConnectionError):
            await breaker.call(dependency)


def test_breaker_opens_after_consecutive_failures_and_stops_calling() -> None:
    async def scenario() -> None:
        clock = FakeClock()
        breaker = CircuitBreaker(failure_threshold=3, open_for=10.0, clock=clock)
        dependency = Dependency()
        dependency.healthy = False
        await fail_times(breaker, dependency, 2)
        assert state(breaker) is BreakerState.CLOSED
        await fail_times(breaker, dependency, 1)
        assert state(breaker) is BreakerState.OPEN
        for _ in range(5):
            with pytest.raises(BreakerOpen):
                await breaker.call(dependency)
        assert dependency.calls == 3  # open means the dependency gets a rest

    asyncio.run(scenario())


def test_a_success_resets_the_failure_count() -> None:
    async def scenario() -> None:
        breaker = CircuitBreaker(failure_threshold=3, open_for=10.0, clock=FakeClock())
        dependency = Dependency()
        for _ in range(3):
            dependency.healthy = False
            await fail_times(breaker, dependency, 2)
            dependency.healthy = True
            assert await breaker.call(dependency) == "ok"
        assert state(breaker) is BreakerState.CLOSED

    asyncio.run(scenario())


def test_after_the_open_period_one_successful_trial_closes_the_breaker() -> None:
    async def scenario() -> None:
        clock = FakeClock()
        breaker = CircuitBreaker(failure_threshold=1, open_for=10.0, clock=clock)
        dependency = Dependency()
        dependency.healthy = False
        await fail_times(breaker, dependency, 1)
        clock.now += 9.9
        with pytest.raises(BreakerOpen):
            await breaker.call(dependency)
        clock.now += 0.1
        dependency.healthy = True
        assert await breaker.call(dependency) == "ok"
        assert state(breaker) is BreakerState.CLOSED

    asyncio.run(scenario())


def test_a_failed_trial_reopens_for_a_full_period() -> None:
    async def scenario() -> None:
        clock = FakeClock()
        breaker = CircuitBreaker(failure_threshold=5, open_for=10.0, clock=clock)
        dependency = Dependency()
        dependency.healthy = False
        await fail_times(breaker, dependency, 5)
        clock.now += 10
        await fail_times(breaker, dependency, 1)  # the trial: one failure is enough
        assert state(breaker) is BreakerState.OPEN
        clock.now += 9.9
        with pytest.raises(BreakerOpen):
            await breaker.call(dependency)
        assert dependency.calls == 6

    asyncio.run(scenario())


def test_only_one_trial_runs_at_a_time() -> None:
    async def scenario() -> None:
        clock = FakeClock()
        breaker = CircuitBreaker(failure_threshold=1, open_for=10.0, clock=clock)
        dependency = Dependency()
        dependency.healthy = False
        await fail_times(breaker, dependency, 1)
        clock.now += 10
        gate = asyncio.Event()
        trial = asyncio.create_task(breaker.call(blocked_until(gate, "ok")))
        await asyncio.sleep(0.01)
        assert state(breaker) is BreakerState.HALF_OPEN
        with pytest.raises(BreakerOpen, match="trial"):
            await breaker.call(dependency)
        gate.set()
        assert await trial == "ok"
        assert state(breaker) is BreakerState.CLOSED

    asyncio.run(scenario())


def test_a_cancelled_trial_frees_the_trial_slot() -> None:
    async def scenario() -> None:
        clock = FakeClock()
        breaker = CircuitBreaker(failure_threshold=1, open_for=10.0, clock=clock)
        dependency = Dependency()
        dependency.healthy = False
        await fail_times(breaker, dependency, 1)
        clock.now += 10
        trial = asyncio.create_task(breaker.call(blocked_until(asyncio.Event())))
        await asyncio.sleep(0.01)
        trial.cancel()
        with pytest.raises(asyncio.CancelledError):
            await trial
        dependency.healthy = True
        assert await breaker.call(dependency) == "ok"
        assert state(breaker) is BreakerState.CLOSED

    asyncio.run(scenario())


def test_slow_results_from_before_the_breaker_opened_are_ignored() -> None:
    async def scenario() -> None:
        clock = FakeClock()
        breaker = CircuitBreaker(failure_threshold=2, open_for=10.0, clock=clock)
        dependency = Dependency()
        gates = [asyncio.Event(), asyncio.Event(), asyncio.Event()]
        early, late = (asyncio.create_task(breaker.call(blocked_until(g, "ok"))) for g in gates[:2])
        await asyncio.sleep(0.01)
        dependency.healthy = False
        await fail_times(breaker, dependency, 2)
        assert state(breaker) is BreakerState.OPEN
        gates[0].set()
        assert await early == "ok"
        assert state(breaker) is BreakerState.OPEN  # a success from before does not close it
        clock.now += 10
        trial = asyncio.create_task(breaker.call(blocked_until(gates[2], "ok")))
        await asyncio.sleep(0.01)
        gates[1].set()
        assert await late == "ok"
        assert state(breaker) is BreakerState.HALF_OPEN  # nor is it taken for the trial
        with pytest.raises(BreakerOpen, match="trial"):
            await breaker.call(dependency)
        gates[2].set()
        assert await trial == "ok"
        assert state(breaker) is BreakerState.CLOSED

    asyncio.run(scenario())


def test_errors_that_are_not_dependency_failures_do_not_open_the_breaker() -> None:
    async def scenario() -> None:
        breaker = CircuitBreaker(
            failure_threshold=2, open_for=10.0, clock=FakeClock(), failure_types=(ConnectionError,)
        )
        not_found = Dependency(error=LookupError)
        not_found.healthy = False
        broken = Dependency()
        broken.healthy = False
        await fail_times(breaker, broken, 1)
        for _ in range(5):
            with pytest.raises(LookupError):
                await breaker.call(not_found)
        await fail_times(breaker, broken, 1)
        assert state(breaker) is BreakerState.CLOSED  # the lookups answered, resetting the count

    asyncio.run(scenario())


@pytest.mark.parametrize(("threshold", "open_for"), [(0, 1.0), (1, 0.0)])
def test_breaker_settings_must_be_positive(threshold: int, open_for: float) -> None:
    with pytest.raises(ValueError, match="failure_threshold"):
        CircuitBreaker(threshold, open_for)
