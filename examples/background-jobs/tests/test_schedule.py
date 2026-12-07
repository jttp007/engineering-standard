from __future__ import annotations

import sqlite3
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from jobs import queue, schedule, worker
from jobs.schedule import Plan, Schedule

NEW_YORK = ZoneInfo("America/New_York")
MADRID = ZoneInfo("Europe/Madrid")


def utc(year: int, month: int, day: int, hour: int = 0, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=UTC)


def local(slot: datetime, tz: ZoneInfo) -> str:
    return slot.astimezone(tz).isoformat()


def jobs(db: sqlite3.Connection) -> list[tuple[str, str, str]]:
    return db.execute("SELECT kind, dedup_key, payload FROM jobs ORDER BY id").fetchall()


# Time zones and daylight saving time


def test_spring_forward_gap_runs_once_at_the_shifted_time() -> None:
    report = Schedule("report", time(2, 30), NEW_YORK)
    # 2026-03-08: clocks jump from 02:00 to 03:00, so 02:30 does not exist.
    assert [local(schedule.slot_for(report, date(2026, 3, d)), NEW_YORK) for d in (7, 8, 9)] == [
        "2026-03-07T02:30:00-05:00",
        "2026-03-08T03:30:00-04:00",
        "2026-03-09T02:30:00-04:00",
    ]


def test_fall_back_fold_runs_once_at_the_first_occurrence() -> None:
    report = Schedule("report", time(1, 30), NEW_YORK)
    # 2026-11-01: clocks fall back from 02:00 to 01:00, so 01:30 happens twice.
    slots = schedule.slots_between(report, utc(2026, 10, 31, 12), utc(2026, 11, 2, 12))
    assert [local(slot, NEW_YORK) for slot in slots] == [
        "2026-11-01T01:30:00-04:00",
        "2026-11-02T01:30:00-05:00",
    ]


def test_european_transitions_use_the_zone_rules() -> None:
    report = Schedule("report", time(2, 30), MADRID)
    assert local(schedule.slot_for(report, date(2026, 3, 29)), MADRID) == (
        "2026-03-29T03:30:00+02:00"
    )
    assert schedule.slot_for(report, date(2026, 10, 25)) == utc(2026, 10, 25, 0, 30)


def test_adding_24_hours_drifts_off_the_wall_clock_time() -> None:
    report = Schedule("report", time(2, 30), NEW_YORK)
    naive_next = schedule.slot_for(report, date(2026, 3, 7)) + timedelta(hours=48)
    assert local(naive_next, NEW_YORK) == "2026-03-09T03:30:00-04:00"
    assert local(schedule.slot_for(report, date(2026, 3, 9)), NEW_YORK) == (
        "2026-03-09T02:30:00-04:00"
    )


def test_slots_between_is_half_open() -> None:
    report = Schedule("report", time(9, 0), ZoneInfo("UTC"))
    slots = schedule.slots_between(report, utc(2026, 12, 1, 9), utc(2026, 12, 3, 9))
    assert slots == [utc(2026, 12, 2, 9), utc(2026, 12, 3, 9)]


def test_evening_slot_is_found_when_the_utc_date_is_already_tomorrow() -> None:
    nightly = Schedule("nightly", time(23, 0), NEW_YORK)
    # 03:00 UTC on 2 December is still 22:00 on 1 December in New York.
    slots = schedule.slots_between(nightly, utc(2026, 12, 2, 3), utc(2026, 12, 2, 5))
    assert [local(slot, NEW_YORK) for slot in slots] == ["2026-12-01T23:00:00-05:00"]


def test_naive_datetimes_are_rejected(db: sqlite3.Connection) -> None:
    report = Schedule("report", time(9, 0), NEW_YORK)
    naive = datetime(2026, 12, 1, 9)
    with pytest.raises(ValueError, match="timezone-aware"):
        schedule.slots_between(report, naive, utc(2026, 12, 2))
    with pytest.raises(ValueError, match="timezone-aware"):
        schedule.tick(db, report, now=naive)


def test_schedule_definition_is_validated() -> None:
    with pytest.raises(ValueError, match="wall-clock"):
        Schedule("report", time(9, 0, tzinfo=UTC), NEW_YORK)
    with pytest.raises(ValueError, match="max_catch_up"):
        Schedule("report", time(9, 0), NEW_YORK, max_catch_up=0)


# Missed runs


def test_after_downtime_the_default_runs_only_the_newest_slot() -> None:
    report = Schedule("report", time(9, 0), ZoneInfo("UTC"))
    result = schedule.plan(report, since=utc(2026, 12, 1, 10), now=utc(2026, 12, 4, 12))
    assert result == Plan(
        run=[utc(2026, 12, 4, 9)], skipped=[utc(2026, 12, 2, 9), utc(2026, 12, 3, 9)]
    )


def test_bounded_catch_up_skips_slots_past_the_deadline() -> None:
    report = Schedule(
        "report", time(9, 0), ZoneInfo("UTC"), deadline=timedelta(days=2, hours=2), max_catch_up=5
    )
    result = schedule.plan(report, since=utc(2026, 12, 1, 10), now=utc(2026, 12, 5, 10))
    assert result.run == [utc(2026, 12, 3, 9), utc(2026, 12, 4, 9), utc(2026, 12, 5, 9)]
    assert result.skipped == [utc(2026, 12, 2, 9)]


def test_catch_up_limit_applies_after_the_deadline() -> None:
    report = Schedule(
        "report", time(9, 0), ZoneInfo("UTC"), deadline=timedelta(days=2, hours=2), max_catch_up=2
    )
    result = schedule.plan(report, since=utc(2026, 12, 1, 10), now=utc(2026, 12, 5, 10))
    assert result.run == [utc(2026, 12, 4, 9), utc(2026, 12, 5, 9)]
    assert result.skipped == [utc(2026, 12, 2, 9), utc(2026, 12, 3, 9)]


# Ticking and replicas


def test_first_tick_records_the_cursor_without_backfilling(db: sqlite3.Connection) -> None:
    report = Schedule("report", time(9, 0), NEW_YORK)
    assert schedule.tick(db, report, now=utc(2026, 12, 1, 20)) == Plan(run=[], skipped=[])
    assert jobs(db) == []
    result = schedule.tick(db, report, now=utc(2026, 12, 2, 15))
    assert result.run == [utc(2026, 12, 2, 14)]
    assert jobs(db) == [
        ("report", "schedule:report:2026-12-02", '{"slot": "2026-12-02T14:00:00+00:00"}')
    ]
    assert schedule.tick(db, report, now=utc(2026, 12, 2, 16)) == Plan(run=[], skipped=[])
    assert len(jobs(db)) == 1


def test_two_replicas_ticking_together_create_one_job(
    db: sqlite3.Connection, other: sqlite3.Connection
) -> None:
    report = Schedule("report", time(9, 0), NEW_YORK)
    schedule.tick(db, report, now=utc(2026, 12, 1, 20))
    first = schedule.tick(db, report, now=utc(2026, 12, 2, 15))
    second = schedule.tick(other, report, now=utc(2026, 12, 2, 15))
    assert (len(first.run), len(second.run)) == (1, 0)
    assert len(jobs(db)) == 1


def test_a_cursor_restored_from_backup_does_not_duplicate_a_slot(db: sqlite3.Connection) -> None:
    report = Schedule("report", time(9, 0), NEW_YORK)
    schedule.tick(db, report, now=utc(2026, 12, 1, 20))
    schedule.tick(db, report, now=utc(2026, 12, 2, 15))
    db.execute(
        "UPDATE schedule_cursor SET through = ? WHERE name = 'report'",
        (utc(2026, 12, 1, 20).timestamp(),),
    )
    replanned = schedule.tick(db, report, now=utc(2026, 12, 2, 15))
    assert replanned.run == [utc(2026, 12, 2, 14)]  # planned again...
    assert len(jobs(db)) == 1  # ...but the dedup key holds


def test_a_clock_that_moves_backwards_enqueues_nothing(db: sqlite3.Connection) -> None:
    report = Schedule("report", time(9, 0), NEW_YORK)
    schedule.tick(db, report, now=utc(2026, 12, 2, 20))
    assert schedule.tick(db, report, now=utc(2026, 12, 2, 10)) == Plan(run=[], skipped=[])
    stored = db.execute("SELECT through FROM schedule_cursor").fetchone()[0]
    assert stored == utc(2026, 12, 2, 20).timestamp()


def test_scheduled_slot_runs_through_the_queue(db: sqlite3.Connection) -> None:
    report = Schedule("report", time(9, 0), NEW_YORK)
    schedule.tick(db, report, now=utc(2026, 12, 1, 20))
    schedule.tick(db, report, now=utc(2026, 12, 2, 15))
    ran: list[str] = []

    def build_report(db: sqlite3.Connection, payload: dict[str, Any]) -> None:
        ran.append(payload["slot"])

    outcome = worker.run_once(
        db,
        "w1",
        {"report": build_report},
        now=utc(2026, 12, 2, 15).timestamp(),
        lease_seconds=60,
        backoff=queue.Backoff(),
        rand=lambda: 0.0,
    )
    assert outcome is worker.Outcome.DONE
    assert ran == ["2026-12-02T14:00:00+00:00"]
