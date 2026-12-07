"""Admission control, deadlines, and a circuit breaker.

Each control decides early and cheaply whether work is still worth doing:
reject when the queue is full, skip work whose caller has already given up,
and stop calling a dependency that keeps failing so it can recover.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from enum import StrEnum

Clock = Callable[[], float]


class Rejected(Exception):
    """Shed: the caller should get a fast 503 or 429, with Retry-After where useful."""


class DeadlineExceeded(Exception):
    """The caller's deadline passed; the result would be useless."""


@dataclass(frozen=True, slots=True)
class Deadline:
    """An absolute deadline that is passed down the call chain as remaining time."""

    expires_at: float
    clock: Clock = field(default=time.monotonic, compare=False)

    @classmethod
    def after(cls, seconds: float, clock: Clock = time.monotonic) -> Deadline:
        return cls(clock() + seconds, clock)

    def remaining(self) -> float:
        return max(0.0, self.expires_at - self.clock())

    @property
    def expired(self) -> bool:
        return self.remaining() == 0.0

    def check(self) -> None:
        if self.expired:
            raise DeadlineExceeded("deadline passed before the work started")

    def budget_for_call(self, reserve: float) -> float:
        """Timeout for a downstream call: what is left, minus time kept for our own reply."""
        budget = self.remaining() - reserve
        if budget <= 0:
            raise DeadlineExceeded("not enough time left to call the dependency")
        return budget


class AdmissionController:
    """Bound concurrent work and queued work; never queue longer than ``max_wait``."""

    def __init__(self, max_concurrent: int, max_queue: int, max_wait: float) -> None:
        if max_concurrent < 1 or max_queue < 0 or max_wait <= 0:
            raise ValueError("max_concurrent >= 1, max_queue >= 0, max_wait > 0")
        self._slots = asyncio.Semaphore(max_concurrent)
        self._max_queue = max_queue
        self._max_wait = max_wait
        self._waiting = 0
        self.rejected = 0
        self.timed_out = 0

    async def run[T](self, work: Callable[[], Awaitable[T]], deadline: Deadline | None = None) -> T:
        if self._slots.locked():
            if self._waiting >= self._max_queue:
                self.rejected += 1
                raise Rejected("queue full")
            self._waiting += 1
            try:
                wait = self._max_wait
                if deadline is not None:
                    wait = min(wait, deadline.remaining())
                await asyncio.wait_for(self._slots.acquire(), timeout=wait)
            except TimeoutError:
                self.timed_out += 1
                raise Rejected("waited too long for a slot") from None
            finally:
                self._waiting -= 1
        else:
            await self._slots.acquire()
        try:
            if deadline is not None:
                deadline.check()
            return await work()
        finally:
            self._slots.release()


class BreakerState(StrEnum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class BreakerOpen(Exception):
    """The dependency is failing; use the fallback without calling it."""


class CircuitBreaker:
    """Open after ``failure_threshold`` consecutive failures; after ``open_for``
    seconds let one trial call through; close on its success, reopen on failure.

    Only exceptions in ``failure_types`` count against the dependency: a "not
    found" or a validation error is a healthy answer. Results of calls admitted
    before the state changed are ignored, so a slow success cannot close a
    breaker that has since opened.
    """

    def __init__(
        self,
        failure_threshold: int,
        open_for: float,
        clock: Clock = time.monotonic,
        failure_types: tuple[type[Exception], ...] = (Exception,),
    ) -> None:
        if failure_threshold < 1 or open_for <= 0:
            raise ValueError("failure_threshold >= 1 and open_for > 0")
        self.failure_threshold = failure_threshold
        self.open_for = open_for
        self.failure_types = failure_types
        self._clock = clock
        self._failures = 0
        self._opened_at = 0.0
        self._trial_in_flight = False
        self._generation = 0  # bumped on every state change
        self.state = BreakerState.CLOSED

    def _transition(self, state: BreakerState) -> None:
        self.state = state
        self._generation += 1
        self._failures = 0
        if state is BreakerState.OPEN:
            self._opened_at = self._clock()

    def _admit(self) -> int:
        if self.state is BreakerState.OPEN:
            if self._clock() - self._opened_at < self.open_for:
                raise BreakerOpen("circuit open")
            self._transition(BreakerState.HALF_OPEN)
        if self.state is BreakerState.HALF_OPEN:
            if self._trial_in_flight:
                raise BreakerOpen("trial call in progress")
            self._trial_in_flight = True
        return self._generation

    def _record(self, generation: int, success: bool) -> None:
        if generation != self._generation:
            return  # admitted under an earlier state; its result is stale
        if self.state is BreakerState.HALF_OPEN:
            self._trial_in_flight = False
            self._transition(BreakerState.CLOSED if success else BreakerState.OPEN)
        elif success:
            self._failures = 0
        else:
            self._failures += 1
            if self._failures >= self.failure_threshold:
                self._transition(BreakerState.OPEN)

    async def call[T](self, operation: Callable[[], Awaitable[T]]) -> T:
        generation = self._admit()
        try:
            result = await operation()
        except self.failure_types:
            self._record(generation, success=False)
            raise
        except Exception:
            self._record(generation, success=True)  # the dependency answered
            raise
        except BaseException:
            # Cancelled: no verdict on the dependency, but free the trial slot.
            if self.state is BreakerState.HALF_OPEN and generation == self._generation:
                self._trial_in_flight = False
            raise
        self._record(generation, success=True)
        return result
