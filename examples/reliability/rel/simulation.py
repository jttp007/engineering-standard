"""A deterministic simulation of a server under overload.

Requests arrive at a steady rate; ``workers`` handle them one at a time for
``service_time`` seconds each. A response is useful (goodput) only if it
arrives before the client's ``timeout``. Without load shedding the queue
grows without bound and almost every response arrives too late; shedding
keeps the server doing only work that can still succeed.
"""

from __future__ import annotations

import heapq
from collections import deque
from dataclasses import dataclass
from enum import StrEnum


class Policy(StrEnum):
    NONE = "none"  # queue everything, serve in arrival order
    BOUNDED_QUEUE = "bounded_queue"  # reject on arrival when the queue is full
    DROP_EXPIRED = "drop_expired"  # skip queued work whose client has given up


@dataclass(frozen=True, slots=True)
class Stats:
    offered: int
    served: int
    good: int
    rejected: int
    dropped: int
    duration: float

    @property
    def goodput(self) -> float:
        return self.good / self.duration

    @property
    def wasted(self) -> int:
        """Requests the server finished after the client had given up."""
        return self.served - self.good


def simulate(
    *,
    arrival_rate: float,
    service_time: float,
    workers: int,
    timeout: float,
    duration: float,
    policy: Policy,
    max_queue: int = 0,
) -> Stats:
    if arrival_rate <= 0 or service_time <= 0 or workers < 1 or timeout <= 0 or duration <= 0:
        raise ValueError("rates, times, and workers must be positive")
    if policy is Policy.BOUNDED_QUEUE and max_queue < 1:
        raise ValueError("a bounded queue needs max_queue >= 1")
    arrivals = [i / arrival_rate for i in range(int(duration * arrival_rate))]
    free_at = [0.0] * workers  # min-heap of times each worker becomes free
    heapq.heapify(free_at)
    queue: deque[float] = deque()
    served = good = rejected = dropped = 0

    def start_ready_work(now: float) -> None:
        nonlocal served, good, dropped
        while queue and free_at[0] <= now:
            worker_free = heapq.heappop(free_at)
            arrived = queue.popleft()
            start = max(worker_free, arrived)
            if policy is Policy.DROP_EXPIRED and start + service_time - arrived > timeout:
                dropped += 1
                heapq.heappush(free_at, worker_free)
                continue
            finish = start + service_time
            served += 1
            if finish - arrived <= timeout:
                good += 1
            heapq.heappush(free_at, finish)

    for arrived in arrivals:
        start_ready_work(arrived)
        if policy is Policy.BOUNDED_QUEUE and len(queue) >= max_queue:
            rejected += 1
            continue
        queue.append(arrived)
        start_ready_work(arrived)
    start_ready_work(float("inf"))
    return Stats(len(arrivals), served, good, rejected, dropped, duration)
