"""Run one job: lease it, call its handler, and record exactly one outcome.

The handler runs inside the transaction that marks the job done. Its own database
writes and the completion therefore commit together, and a worker whose lease was
taken over (a "zombie") has its writes rolled back by the fencing check.

Only the database part is atomic. A handler that calls another system (e-mail,
payments) must pass an idempotency key such as the job id, because a retry after a
crash will call that system again.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Mapping
from enum import StrEnum
from typing import Any

from jobs import queue
from jobs.db import transaction

Handler = Callable[[sqlite3.Connection, dict[str, Any]], None]

MAX_ERROR_CHARS = 200


class TransientError(Exception):
    """Worth retrying later: a timeout, throttling, a dependency that is briefly down."""


class Outcome(StrEnum):
    IDLE = "idle"
    DONE = "done"
    RETRY = "retry"
    DEAD = "dead"
    STALE = "stale"


def describe(exc: BaseException) -> str:
    """A short error summary for the job row. Never store the payload or a traceback."""
    return f"{type(exc).__name__}: {exc}"[:MAX_ERROR_CHARS]


def process(
    db: sqlite3.Connection,
    held: queue.Lease,
    handlers: Mapping[str, Handler],
    *,
    now: float,
    backoff: queue.Backoff,
    rand: Callable[[], float],
) -> Outcome:
    handler = handlers.get(held.kind)
    try:
        if handler is None:
            raise LookupError(f"no handler for job kind {held.kind!r}")
        with transaction(db):
            handler(db, held.payload)
            queue.complete(db, held)
        return Outcome.DONE
    except queue.StaleLease:
        return Outcome.STALE
    except TransientError as exc:
        return _record(db, held, exc, now=now, retryable=True, backoff=backoff, rand=rand)
    except Exception as exc:  # anything else is a bug or bad data: retrying will not help
        return _record(db, held, exc, now=now, retryable=False, backoff=backoff, rand=rand)


def _record(
    db: sqlite3.Connection,
    held: queue.Lease,
    exc: Exception,
    *,
    now: float,
    retryable: bool,
    backoff: queue.Backoff,
    rand: Callable[[], float],
) -> Outcome:
    try:
        retrying = queue.fail(
            db, held, describe(exc), now=now, retryable=retryable, backoff=backoff, rand=rand
        )
    except queue.StaleLease:
        return Outcome.STALE
    return Outcome.RETRY if retrying else Outcome.DEAD


def run_once(
    db: sqlite3.Connection,
    worker: str,
    handlers: Mapping[str, Handler],
    *,
    now: float,
    lease_seconds: float,
    backoff: queue.Backoff,
    rand: Callable[[], float],
) -> Outcome:
    held = queue.lease(db, worker, now=now, duration=lease_seconds)
    if held is None:
        return Outcome.IDLE
    return process(db, held, handlers, now=now, backoff=backoff, rand=rand)
