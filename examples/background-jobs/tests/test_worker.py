from __future__ import annotations

import sqlite3
from typing import Any

import pytest

from jobs import queue, worker
from jobs.worker import Outcome, TransientError

BACKOFF = queue.Backoff(base=1.0, cap=60.0)


def one() -> float:
    return 1.0


def setup_sent(db: sqlite3.Connection) -> None:
    db.execute("CREATE TABLE IF NOT EXISTS sent (job_to TEXT NOT NULL)")


def send(db: sqlite3.Connection, payload: dict[str, Any]) -> None:
    db.execute("INSERT INTO sent (job_to) VALUES (?)", (payload["to"],))


def sent(db: sqlite3.Connection) -> list[str]:
    return [row[0] for row in db.execute("SELECT job_to FROM sent ORDER BY rowid")]


def run(db: sqlite3.Connection, handlers: dict[str, worker.Handler], now: float) -> Outcome:
    return worker.run_once(db, "w1", handlers, now=now, lease_seconds=30, backoff=BACKOFF, rand=one)


def enqueue(db: sqlite3.Connection, kind: str = "email", max_attempts: int = 3) -> int:
    setup_sent(db)
    job_id, _ = queue.enqueue(
        db, kind, {"to": "a@example.com"}, dedup_key="k", now=0, max_attempts=max_attempts
    )
    return job_id


def job(db: sqlite3.Connection, job_id: int) -> tuple[str, int, str | None]:
    row = db.execute(
        "SELECT state, attempts, last_error FROM jobs WHERE id = ?", (job_id,)
    ).fetchone()
    return row[0], row[1], row[2]


def test_idle_when_the_queue_is_empty(db: sqlite3.Connection) -> None:
    assert run(db, {}, 0) is Outcome.IDLE


def test_success_commits_the_handlers_writes_with_completion(db: sqlite3.Connection) -> None:
    job_id = enqueue(db)
    assert run(db, {"email": send}, 0) is Outcome.DONE
    assert sent(db) == ["a@example.com"]
    assert job(db, job_id)[0] == "done"


def test_transient_error_retries_after_backoff_then_succeeds(db: sqlite3.Connection) -> None:
    job_id = enqueue(db)
    calls: list[int] = []

    def flaky(db: sqlite3.Connection, payload: dict[str, Any]) -> None:
        calls.append(1)
        send(db, payload)
        if len(calls) == 1:
            raise TransientError("smtp 421 try again later")

    assert run(db, {"email": flaky}, 0) is Outcome.RETRY
    assert sent(db) == []  # the failed attempt's write rolled back
    assert run(db, {"email": flaky}, 0.5) is Outcome.IDLE  # still backing off
    assert run(db, {"email": flaky}, 1) is Outcome.DONE
    assert sent(db) == ["a@example.com"]
    assert job(db, job_id) == ("done", 2, "TransientError: smtp 421 try again later")


def test_transient_errors_exhaust_the_attempts_into_dead_letters(db: sqlite3.Connection) -> None:
    job_id = enqueue(db, max_attempts=2)

    def down(db: sqlite3.Connection, payload: dict[str, Any]) -> None:
        raise TransientError("connection refused")

    assert run(db, {"email": down}, 0) is Outcome.RETRY
    assert run(db, {"email": down}, 100) is Outcome.DEAD
    assert job(db, job_id) == ("dead", 2, "TransientError: connection refused")


def test_a_bug_goes_to_dead_letters_without_retrying(db: sqlite3.Connection) -> None:
    job_id = enqueue(db)

    def broken(db: sqlite3.Connection, payload: dict[str, Any]) -> None:
        send(db, payload)
        raise KeyError("template")

    assert run(db, {"email": broken}, 0) is Outcome.DEAD
    assert sent(db) == []
    assert job(db, job_id) == ("dead", 1, "KeyError: 'template'")


def test_an_unknown_job_kind_goes_to_dead_letters(db: sqlite3.Connection) -> None:
    job_id = enqueue(db, kind="fax")
    assert run(db, {"email": send}, 0) is Outcome.DEAD
    assert job(db, job_id) == ("dead", 1, "LookupError: no handler for job kind 'fax'")


def test_a_zombie_workers_writes_are_rolled_back(
    db: sqlite3.Connection, other: sqlite3.Connection
) -> None:
    enqueue(db)
    zombie = queue.lease(db, "w1", now=0, duration=30)
    successor = queue.lease(other, "w2", now=31, duration=30)
    assert zombie is not None
    assert successor is not None
    handlers = {"email": send}
    assert (
        worker.process(other, successor, handlers, now=31, backoff=BACKOFF, rand=one)
        is Outcome.DONE
    )
    assert worker.process(db, zombie, handlers, now=40, backoff=BACKOFF, rand=one) is Outcome.STALE
    assert sent(db) == ["a@example.com"]


def test_a_zombie_cannot_reschedule_a_job_it_lost(
    db: sqlite3.Connection, other: sqlite3.Connection
) -> None:
    job_id = enqueue(db)
    zombie = queue.lease(db, "w1", now=0, duration=30)
    queue.lease(other, "w2", now=31, duration=30)
    assert zombie is not None

    def down(db: sqlite3.Connection, payload: dict[str, Any]) -> None:
        raise TransientError("timeout")

    outcome = worker.process(db, zombie, {"email": down}, now=40, backoff=BACKOFF, rand=one)
    assert outcome is Outcome.STALE
    assert job(db, job_id) == ("leased", 2, None)


def test_interruption_propagates_and_the_job_is_recovered_after_the_lease(
    db: sqlite3.Connection,
) -> None:
    job_id = enqueue(db)

    def interrupted(db: sqlite3.Connection, payload: dict[str, Any]) -> None:
        send(db, payload)
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        run(db, {"email": interrupted}, 0)
    assert sent(db) == []
    assert job(db, job_id) == ("leased", 1, None)
    assert run(db, {"email": send}, 29) is Outcome.IDLE
    assert run(db, {"email": send}, 30) is Outcome.DONE
    assert job(db, job_id) == ("done", 2, None)


def test_error_summary_is_bounded() -> None:
    summary = worker.describe(ValueError("x" * 1000))
    assert summary.startswith("ValueError: xxx")
    assert len(summary) == worker.MAX_ERROR_CHARS
