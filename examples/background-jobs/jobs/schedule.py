"""Daily schedules in a named time zone, a missed-run policy, and one job per slot.

The scheduler does not run the work. Each tick enqueues one job per due slot,
with the dedup key ``schedule:<name>:<local date>``, and the queue supplies leases
and retries. Two replicas that tick at once, or a cursor restored from an old
backup, still produce one job per slot.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from jobs import queue
from jobs.db import transaction


@dataclass(frozen=True)
class Schedule:
    """Run once a day at wall-clock time ``at`` in ``tz``.

    ``deadline``: skip a slot that is more than this late (a 09:00 digest sent at
    18:00 is worse than none). ``max_catch_up``: after downtime, run at most this
    many of the newest missed slots and skip the older ones.
    """

    name: str
    at: time
    tz: ZoneInfo
    deadline: timedelta | None = None
    max_catch_up: int = 1

    def __post_init__(self) -> None:
        if self.at.tzinfo is not None:
            raise ValueError("give `at` as a wall-clock time without tzinfo; set `tz` instead")
        if self.max_catch_up < 1:
            raise ValueError("max_catch_up must be at least 1")


@dataclass(frozen=True)
class Plan:
    run: list[datetime]
    skipped: list[datetime]


def slot_for(schedule: Schedule, day: date) -> datetime:
    """The UTC instant of ``day`` at ``schedule.at`` in the schedule's time zone.

    With ``fold=0`` (PEP 495) a wall-clock time inside the spring-forward gap maps
    to the instant one gap later (02:30 becomes 03:30), and a time that occurs
    twice at fall-back maps to its first occurrence. Every day has one slot.
    """
    return datetime.combine(day, schedule.at, tzinfo=schedule.tz).astimezone(UTC)


def slots_between(schedule: Schedule, start: datetime, end: datetime) -> list[datetime]:
    """Slots in the half-open interval ``(start, end]``, oldest first."""
    if start.tzinfo is None or end.tzinfo is None:
        raise ValueError("start and end must be timezone-aware")
    day = start.astimezone(schedule.tz).date() - timedelta(days=1)
    last = end.astimezone(schedule.tz).date() + timedelta(days=1)
    slots = []
    while day <= last:
        slot = slot_for(schedule, day)
        if start < slot <= end:
            slots.append(slot)
        day += timedelta(days=1)
    return slots


def plan(schedule: Schedule, *, since: datetime, now: datetime) -> Plan:
    due = slots_between(schedule, since, now)
    skipped: list[datetime] = []
    if schedule.deadline is not None:
        deadline = schedule.deadline
        skipped = [slot for slot in due if now - slot > deadline]
        due = [slot for slot in due if now - slot <= deadline]
    if len(due) > schedule.max_catch_up:
        skipped += due[: -schedule.max_catch_up]
        due = due[-schedule.max_catch_up :]
    return Plan(run=due, skipped=sorted(skipped))


def slot_key(schedule: Schedule, slot: datetime) -> str:
    return f"schedule:{schedule.name}:{slot.astimezone(schedule.tz).date().isoformat()}"


def tick(db: sqlite3.Connection, schedule: Schedule, *, now: datetime) -> Plan:
    """Enqueue the due slots since the last tick and advance the cursor.

    The first tick only records the cursor: a new schedule does not backfill
    history. A clock that moved backwards enqueues nothing and keeps the cursor.
    """
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    with transaction(db):
        row = db.execute(
            "SELECT through FROM schedule_cursor WHERE name = ?", (schedule.name,)
        ).fetchone()
        if row is None:
            db.execute(
                "INSERT INTO schedule_cursor (name, through) VALUES (?, ?)",
                (schedule.name, now.timestamp()),
            )
            return Plan(run=[], skipped=[])
        since = datetime.fromtimestamp(row[0], UTC)
        if now <= since:
            return Plan(run=[], skipped=[])
        result = plan(schedule, since=since, now=now)
        for slot in result.run:
            queue.enqueue(
                db,
                schedule.name,
                {"slot": slot.isoformat()},
                dedup_key=slot_key(schedule, slot),
                now=now.timestamp(),
            )
        db.execute(
            "UPDATE schedule_cursor SET through = ? WHERE name = ?",
            (now.timestamp(), schedule.name),
        )
    return result
