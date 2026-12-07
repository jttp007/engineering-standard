"""A deterministic load generator that shows coordinated omission.

The generator sends requests on a fixed schedule over one connection, so a
request can only go out once the previous answer has arrived. When the server
stalls, the requests that should have been sent during the stall go out late.
Measuring from the actual send time (as many tools do) hides the stall; measuring
from the time each request was scheduled (as wrk2 and k6's arrival-rate
executors are designed to) shows what users would have seen.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum


class MeasureFrom(StrEnum):
    SEND = "send"  # latency = response - actual send time (coordinated omission)
    SCHEDULE = "schedule"  # latency = response - intended send time (corrected)


@dataclass(frozen=True, slots=True)
class Stall:
    start: float
    end: float


@dataclass(frozen=True, slots=True)
class Run:
    latencies: tuple[float, ...]
    late_sends: int  # requests sent after their scheduled time: the target rate was missed


def _finish(start: float, service_time: float, stalls: Sequence[Stall]) -> float:
    """When a request that reaches the server at ``start`` is answered.

    A stall (a garbage-collection pause, a lock, a failover) delays work that
    arrives during it and stretches work already in progress when it begins.
    """
    for stall in stalls:
        if stall.start <= start < stall.end:
            start = stall.end
    finish = start + service_time
    for stall in stalls:
        if start < stall.start < finish:
            finish += stall.end - stall.start
    return finish


def constant_rate(
    *,
    rate: float,
    duration: float,
    service_time: float,
    stalls: Sequence[Stall] = (),
    measure_from: MeasureFrom,
) -> Run:
    if rate <= 0 or duration <= 0 or service_time <= 0:
        raise ValueError("rate, duration, and service time must be positive")
    interval = 1 / rate
    connection_free = 0.0
    latencies: list[float] = []
    late = 0
    for i in range(round(duration * rate)):
        scheduled = i * interval
        sent = max(scheduled, connection_free)
        if sent > scheduled:
            late += 1
        finished = _finish(sent, service_time, stalls)
        connection_free = finished
        origin = sent if measure_from is MeasureFrom.SEND else scheduled
        latencies.append(finished - origin)
    return Run(tuple(latencies), late)
