from __future__ import annotations

import sqlite3
import threading
from pathlib import Path

import pytest

from jobs import queue
from jobs.db import connect, transaction

NO_JITTER = queue.Backoff(base=2.0, cap=60.0)


def one() -> float:
    return 1.0


def state(db: sqlite3.Connection, job_id: int) -> tuple[str, int, str | None]:
    row = db.execute(
        "SELECT state, attempts, last_error FROM jobs WHERE id = ?", (job_id,)
    ).fetchone()
    return row[0], row[1], row[2]


def add(db: sqlite3.Connection, key: str, *, now: float = 0.0, **kwargs: float) -> int:
    job_id, created = queue.enqueue(
        db,
        "email",
        {"to": key},
        dedup_key=key,
        now=now,
        max_attempts=int(kwargs.get("max_attempts", 3)),
        delay=kwargs.get("delay", 0.0),
    )
    assert created
    return job_id


def take(db: sqlite3.Connection, worker: str, now: float) -> queue.Lease:
    held = queue.lease(db, worker, now=now, duration=30)
    assert held is not None
    return held


# Enqueue


def test_enqueue_deduplicates_on_key(db: sqlite3.Connection) -> None:
    first = queue.enqueue(db, "email", {"to": "a"}, dedup_key="welcome:a", now=0)
    second = queue.enqueue(db, "email", {"to": "a"}, dedup_key="welcome:a", now=5)
    assert first == (first[0], True)
    assert second == (first[0], False)
    assert db.execute("SELECT COUNT(*) FROM jobs").fetchone() == (1,)


def test_enqueue_rejects_zero_attempts(db: sqlite3.Connection) -> None:
    with pytest.raises(ValueError, match="max_attempts"):
        queue.enqueue(db, "email", {}, dedup_key="k", now=0, max_attempts=0)


def test_enqueue_joins_the_callers_transaction(db: sqlite3.Connection) -> None:
    def checkout() -> None:
        with transaction(db):
            db.execute("INSERT INTO orders (id, total_cents) VALUES ('o1', 100)")
            queue.enqueue(db, "receipt", {"order": "o1"}, dedup_key="receipt:o1", now=0)
            raise RuntimeError("payment declined")

    with pytest.raises(RuntimeError):
        checkout()
    assert db.execute("SELECT COUNT(*) FROM jobs").fetchone() == (0,)


# Lease


def test_lease_returns_none_when_nothing_is_due(db: sqlite3.Connection) -> None:
    assert queue.lease(db, "w1", now=0, duration=30) is None
    add(db, "a", delay=10)
    assert queue.lease(db, "w1", now=9.9, duration=30) is None
    held = queue.lease(db, "w1", now=10, duration=30)
    assert held is not None
    assert (held.attempt, held.token, held.until) == (1, 1, 40)


def test_lease_takes_the_oldest_due_job_first(db: sqlite3.Connection) -> None:
    late = add(db, "late", now=5)
    early = add(db, "early", now=1)
    tie = add(db, "tie", now=5)
    assert [take(db, "w", 10).job_id for _ in range(3)] == [early, late, tie]


def test_two_workers_never_hold_the_same_job(
    db: sqlite3.Connection, other: sqlite3.Connection
) -> None:
    add(db, "a")
    add(db, "b")
    first = take(db, "w1", 0)
    second = take(other, "w2", 0)
    assert first.job_id != second.job_id
    assert queue.lease(db, "w3", now=29.9, duration=30) is None


def test_expired_lease_moves_to_a_new_worker_and_fences_the_old_one(
    db: sqlite3.Connection, other: sqlite3.Connection
) -> None:
    job_id = add(db, "a")
    zombie = take(db, "w1", 0)
    successor = take(other, "w2", 30)
    assert (successor.job_id, successor.attempt, successor.token) == (job_id, 2, 2)
    with pytest.raises(queue.StaleLease):
        queue.complete(db, zombie)
    queue.complete(other, successor)
    assert state(db, job_id)[0] == "done"


def test_complete_after_expiry_succeeds_if_nobody_took_the_job(
    db: sqlite3.Connection,
) -> None:
    job_id = add(db, "a")
    held = take(db, "w1", 0)
    assert held.until == 30
    queue.complete(db, held)  # at t > 30: the token, not the clock, decides ownership
    assert state(db, job_id)[0] == "done"


def test_done_jobs_are_not_leased_again(db: sqlite3.Connection) -> None:
    add(db, "a")
    queue.complete(db, take(db, "w1", 0))
    assert queue.lease(db, "w1", now=1000, duration=30) is None


def test_extend_keeps_a_long_job_away_from_other_workers(
    db: sqlite3.Connection, other: sqlite3.Connection
) -> None:
    add(db, "a")
    held = take(db, "w1", 0)
    held = queue.extend(db, held, now=25, duration=30)
    assert held.until == 55
    assert queue.lease(other, "w2", now=54, duration=30) is None
    queue.complete(db, held)


def test_extend_by_a_stale_holder_fails(db: sqlite3.Connection, other: sqlite3.Connection) -> None:
    add(db, "a")
    zombie = take(db, "w1", 0)
    take(other, "w2", 31)
    with pytest.raises(queue.StaleLease):
        queue.extend(db, zombie, now=32, duration=30)


# Retry and dead letters


@pytest.mark.parametrize(
    ("attempt", "ceiling"), [(1, 2.0), (2, 4.0), (3, 8.0), (5, 32.0), (6, 60.0), (20, 60.0)]
)
def test_backoff_is_full_jitter_under_a_capped_exponential(attempt: int, ceiling: float) -> None:
    assert NO_JITTER.delay(attempt, one) == ceiling
    assert NO_JITTER.delay(attempt, lambda: 0.0) == 0.0
    assert NO_JITTER.delay(attempt, lambda: 0.25) == ceiling / 4


def test_backoff_survives_a_huge_attempt_count() -> None:
    assert queue.Backoff(base=1.0, cap=300.0).delay(10_000, one) == 300.0


def test_retryable_failure_is_delayed_by_backoff(db: sqlite3.Connection) -> None:
    job_id = add(db, "a")
    held = take(db, "w1", 100)
    retrying = queue.fail(db, held, "Timeout", now=100, retryable=True, backoff=NO_JITTER, rand=one)
    assert retrying
    assert state(db, job_id) == ("ready", 1, "Timeout")
    assert queue.lease(db, "w1", now=101.9, duration=30) is None
    assert take(db, "w1", 102).attempt == 2


def test_retryable_failure_on_the_last_attempt_is_dead(db: sqlite3.Connection) -> None:
    job_id = add(db, "a", max_attempts=2)
    for now in (0.0, 10.0):
        held = take(db, "w1", now)
        retrying = queue.fail(
            db, held, "Timeout", now=now, retryable=True, backoff=NO_JITTER, rand=one
        )
    assert not retrying
    assert state(db, job_id) == ("dead", 2, "Timeout")


def test_permanent_failure_is_dead_on_the_first_attempt(db: sqlite3.Connection) -> None:
    job_id = add(db, "a")
    held = take(db, "w1", 0)
    assert not queue.fail(
        db, held, "ValueError", now=0, retryable=False, backoff=NO_JITTER, rand=one
    )
    assert state(db, job_id) == ("dead", 1, "ValueError")


def test_fail_by_a_stale_holder_changes_nothing(
    db: sqlite3.Connection, other: sqlite3.Connection
) -> None:
    job_id = add(db, "a")
    zombie = take(db, "w1", 0)
    take(other, "w2", 30)
    with pytest.raises(queue.StaleLease):
        queue.fail(db, zombie, "late", now=31, retryable=True, backoff=NO_JITTER, rand=one)
    assert state(db, job_id) == ("leased", 2, None)


def test_job_whose_worker_dies_on_every_attempt_ends_dead(db: sqlite3.Connection) -> None:
    job_id = add(db, "poison", max_attempts=2)
    take(db, "w1", 0)  # worker crashes: no complete, no fail
    take(db, "w2", 30)  # second and final attempt; it crashes too
    assert queue.lease(db, "w3", now=60, duration=30) is None
    assert state(db, job_id) == ("dead", 2, queue.LEASE_EXPIRED_ON_FINAL_ATTEMPT)


def test_redrive_gives_a_dead_job_a_fresh_budget_and_an_audit_row(
    db: sqlite3.Connection,
) -> None:
    job_id = add(db, "a")
    queue.fail(db, take(db, "w1", 0), "Bug", now=0, retryable=False, backoff=NO_JITTER, rand=one)
    queue.redrive(db, job_id, actor="oncall@example.com", reason="fixed in 1.4.2", now=50)
    assert state(db, job_id) == ("ready", 0, "Bug")
    assert db.execute("SELECT job_id, actor, reason, at FROM redrives").fetchall() == [
        (job_id, "oncall@example.com", "fixed in 1.4.2", 50.0)
    ]
    assert take(db, "w1", 50).attempt == 1


def test_redrive_refuses_a_job_that_is_not_dead(db: sqlite3.Connection) -> None:
    job_id = add(db, "a")
    with pytest.raises(queue.NotDead):
        queue.redrive(db, job_id, actor="oncall", reason="oops", now=0)
    assert db.execute("SELECT COUNT(*) FROM redrives").fetchone() == (0,)


@pytest.mark.parametrize(("actor", "reason"), [("", "why"), ("who", "")])
def test_redrive_requires_actor_and_reason(db: sqlite3.Connection, actor: str, reason: str) -> None:
    with pytest.raises(ValueError, match="actor and a reason"):
        queue.redrive(db, 1, actor=actor, reason=reason, now=0)


# Telemetry


def test_stats_report_depth_and_oldest_due_age(db: sqlite3.Connection) -> None:
    assert queue.stats(db, now=0) == queue.Stats(0, 0, 0, 0, 0.0)
    busy = add(db, "busy", now=0)
    bad = add(db, "bad", now=1)
    assert take(db, "w1", 50).job_id == busy
    failing = take(db, "w2", 50)
    assert failing.job_id == bad
    queue.fail(db, failing, "x", now=50, retryable=False, backoff=NO_JITTER, rand=one)
    add(db, "old", now=10)
    add(db, "new", now=40)
    add(db, "later", now=40, delay=100)
    assert queue.stats(db, now=50) == queue.Stats(
        due=2, delayed=1, leased=1, dead=1, oldest_due_age=40.0
    )


# Concurrency


def test_concurrent_workers_lease_each_job_exactly_once(path: Path, db: sqlite3.Connection) -> None:
    ids = {add(db, f"job-{n}") for n in range(40)}
    seen: list[int] = []
    lock = threading.Lock()

    def work(name: str) -> None:
        conn = connect(path)
        try:
            while (held := queue.lease(conn, name, now=0, duration=600)) is not None:
                queue.complete(conn, held)
                with lock:
                    seen.append(held.job_id)
        finally:
            conn.close()

    threads = [threading.Thread(target=work, args=(f"w{n}",)) for n in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(seen) == sorted(ids)
