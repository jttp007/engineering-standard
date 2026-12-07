"""A durable job queue on SQLite: leases, fencing tokens, retries, and dead letters.

Each job row is the unit of work. A worker *leases* a job for a bounded time; the
lease carries a fencing token that increases every time the job is leased. Every
state change after the lease (complete, fail, extend) checks that token, so a
worker whose lease expired, and whose job another worker has since taken, cannot
overwrite the newer owner's result.

Time is passed in as ``now`` (seconds) so that tests control the clock.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from jobs.db import transaction

LEASE_EXPIRED_ON_FINAL_ATTEMPT = "LeaseExpired: the worker stopped during the final attempt"


class StaleLease(Exception):
    """The lease token no longer matches: another worker owns the job now."""


class NotDead(Exception):
    """Redrive was asked for a job that is not in the dead-letter state."""


@dataclass(frozen=True)
class Lease:
    job_id: int
    kind: str
    payload: dict[str, Any]
    attempt: int
    max_attempts: int
    token: int
    until: float


@dataclass(frozen=True)
class Backoff:
    """Capped exponential backoff with full jitter.

    The delay before attempt ``n + 1`` is uniform in ``[0, min(cap, base * 2 ** (n - 1))]``,
    so workers that failed together do not retry together.
    """

    base: float = 1.0
    cap: float = 300.0

    def delay(self, attempt: int, rand: Callable[[], float]) -> float:
        # Bound the exponent so a large attempt count cannot overflow a float.
        ceiling = min(self.cap, self.base * 2.0 ** min(attempt - 1, 64))
        return rand() * ceiling


@dataclass(frozen=True)
class Stats:
    due: int
    delayed: int
    leased: int
    dead: int
    oldest_due_age: float


def enqueue(
    db: sqlite3.Connection,
    kind: str,
    payload: dict[str, Any],
    *,
    dedup_key: str,
    now: float,
    max_attempts: int = 5,
    delay: float = 0.0,
) -> tuple[int, bool]:
    """Add a job unless one with the same ``dedup_key`` exists.

    Returns ``(job_id, created)``. This is one statement, so it joins the caller's
    transaction when there is one: enqueue together with the business change.
    """
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1")
    cursor = db.execute(
        "INSERT OR IGNORE INTO jobs (kind, payload, dedup_key, state, max_attempts,"
        " available_at, created_at) VALUES (?, ?, ?, 'ready', ?, ?, ?)",
        (kind, json.dumps(payload, sort_keys=True), dedup_key, max_attempts, now + delay, now),
    )
    if cursor.rowcount == 1 and cursor.lastrowid is not None:
        return cursor.lastrowid, True
    row = db.execute("SELECT id FROM jobs WHERE dedup_key = ?", (dedup_key,)).fetchone()
    return int(row[0]), False


def lease(db: sqlite3.Connection, worker: str, *, now: float, duration: float) -> Lease | None:
    """Take the oldest due job, or a job whose previous lease expired."""
    with transaction(db):
        # A worker that crashes on every attempt (out of memory, a hard timeout)
        # never calls fail(); without this sweep its job would loop forever.
        db.execute(
            "UPDATE jobs SET state = 'dead', lease_owner = NULL, lease_until = NULL,"
            " last_error = ? WHERE state = 'leased' AND lease_until <= ?"
            " AND attempts >= max_attempts",
            (LEASE_EXPIRED_ON_FINAL_ATTEMPT, now),
        )
        row = db.execute(
            "SELECT id, kind, payload, attempts, max_attempts, lease_token FROM jobs"
            " WHERE (state = 'ready' AND available_at <= ?)"
            " OR (state = 'leased' AND lease_until <= ?)"
            " ORDER BY available_at, id LIMIT 1",
            (now, now),
        ).fetchone()
        if row is None:
            return None
        job_id, kind, payload, attempts, max_attempts, token = row
        db.execute(
            "UPDATE jobs SET state = 'leased', lease_owner = ?, lease_until = ?,"
            " lease_token = lease_token + 1, attempts = attempts + 1 WHERE id = ?",
            (worker, now + duration, job_id),
        )
    return Lease(
        job_id=job_id,
        kind=kind,
        payload=json.loads(payload),
        attempt=attempts + 1,
        max_attempts=max_attempts,
        token=token + 1,
        until=now + duration,
    )


def _fenced(db: sqlite3.Connection, sql: str, params: tuple[Any, ...], held: Lease) -> None:
    cursor = db.execute(
        sql + " WHERE id = ? AND state = 'leased' AND lease_token = ?",
        (*params, held.job_id, held.token),
    )
    if cursor.rowcount != 1:
        raise StaleLease(f"job {held.job_id}: token {held.token} is no longer current")


def complete(db: sqlite3.Connection, held: Lease) -> None:
    """Mark the job done. Call it in the same transaction as the job's own writes."""
    _fenced(
        db,
        "UPDATE jobs SET state = 'done', lease_owner = NULL, lease_until = NULL",
        (),
        held,
    )


def extend(db: sqlite3.Connection, held: Lease, *, now: float, duration: float) -> Lease:
    """Heartbeat: push the lease deadline out while the job is still running."""
    until = now + duration
    _fenced(db, "UPDATE jobs SET lease_until = ?", (until,), held)
    return Lease(
        job_id=held.job_id,
        kind=held.kind,
        payload=held.payload,
        attempt=held.attempt,
        max_attempts=held.max_attempts,
        token=held.token,
        until=until,
    )


def fail(
    db: sqlite3.Connection,
    held: Lease,
    error: str,
    *,
    now: float,
    retryable: bool,
    backoff: Backoff,
    rand: Callable[[], float],
) -> bool:
    """Record a failure. Returns ``True`` if the job will retry, ``False`` if it is dead."""
    retry = retryable and held.attempt < held.max_attempts
    if retry:
        _fenced(
            db,
            "UPDATE jobs SET state = 'ready', available_at = ?, last_error = ?,"
            " lease_owner = NULL, lease_until = NULL",
            (now + backoff.delay(held.attempt, rand), error),
            held,
        )
    else:
        _fenced(
            db,
            "UPDATE jobs SET state = 'dead', last_error = ?, lease_owner = NULL,"
            " lease_until = NULL",
            (error,),
            held,
        )
    return retry


def redrive(db: sqlite3.Connection, job_id: int, *, actor: str, reason: str, now: float) -> None:
    """Move one dead job back to ready with a fresh attempt budget, and audit who did it."""
    if not actor or not reason:
        raise ValueError("a redrive needs an actor and a reason")
    with transaction(db):
        cursor = db.execute(
            "UPDATE jobs SET state = 'ready', attempts = 0, available_at = ?"
            " WHERE id = ? AND state = 'dead'",
            (now, job_id),
        )
        if cursor.rowcount != 1:
            raise NotDead(f"job {job_id} is not dead")
        db.execute(
            "INSERT INTO redrives (job_id, actor, reason, at) VALUES (?, ?, ?, ?)",
            (job_id, actor, reason, now),
        )


def stats(db: sqlite3.Connection, *, now: float) -> Stats:
    """Queue depth and age: alert on the age of the oldest due job, not on depth alone."""
    due, delayed, leased, dead, oldest = db.execute(
        "SELECT"
        " COALESCE(SUM(state = 'ready' AND available_at <= :now), 0),"
        " COALESCE(SUM(state = 'ready' AND available_at > :now), 0),"
        " COALESCE(SUM(state = 'leased'), 0),"
        " COALESCE(SUM(state = 'dead'), 0),"
        " MIN(CASE WHEN state = 'ready' AND available_at <= :now THEN available_at END)"
        " FROM jobs",
        {"now": now},
    ).fetchone()
    return Stats(
        due=due,
        delayed=delayed,
        leased=leased,
        dead=dead,
        oldest_due_age=0.0 if oldest is None else now - oldest,
    )
