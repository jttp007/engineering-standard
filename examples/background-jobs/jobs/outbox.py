"""Transactional outbox, at-least-once relay, and an idempotent consumer.

``place_order`` writes the order and its event in one transaction, so either both
exist or neither does. ``relay`` publishes unpublished events in order and marks
each one only after the broker accepted it; a crash between the two publishes the
event again on the next run. ``consume`` records each event id in an inbox in the
same transaction as its effect, so a redelivered event changes nothing.

``place_order_dual_write`` is the anti-pattern the outbox replaces.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from jobs.db import transaction

TOPIC_ORDER_PLACED = "order.placed.v1"


@dataclass(frozen=True)
class Event:
    event_id: str
    topic: str
    payload: dict[str, Any]


Publish = Callable[[Event], None]


def _order_event(event_id: str, order_id: str, total_cents: int, now: float) -> Event:
    day = datetime.fromtimestamp(now, UTC).date().isoformat()
    return Event(
        event_id=event_id,
        topic=TOPIC_ORDER_PLACED,
        payload={"order_id": order_id, "total_cents": total_cents, "day": day},
    )


def place_order(
    db: sqlite3.Connection, order_id: str, total_cents: int, *, event_id: str, now: float
) -> None:
    event = _order_event(event_id, order_id, total_cents, now)
    with transaction(db):
        db.execute("INSERT INTO orders (id, total_cents) VALUES (?, ?)", (order_id, total_cents))
        db.execute(
            "INSERT INTO outbox (event_id, topic, payload, created_at) VALUES (?, ?, ?, ?)",
            (event.event_id, event.topic, json.dumps(event.payload, sort_keys=True), now),
        )


def place_order_dual_write(
    db: sqlite3.Connection,
    order_id: str,
    total_cents: int,
    publish: Publish,
    *,
    event_id: str,
    now: float,
) -> None:
    """Anti-pattern: commit, then publish. A failure in between loses the event."""
    with transaction(db):
        db.execute("INSERT INTO orders (id, total_cents) VALUES (?, ?)", (order_id, total_cents))
    publish(_order_event(event_id, order_id, total_cents, now))


def relay(db: sqlite3.Connection, publish: Publish, *, now: float, batch: int = 100) -> int:
    """Publish pending events oldest first; stop at the first failure to keep order.

    Returns how many events were marked published. Run one relay per outbox (or
    claim rows with a lease) so that two relays do not publish the same batch.
    """
    rows = db.execute(
        "SELECT id, event_id, topic, payload FROM outbox WHERE published_at IS NULL"
        " ORDER BY id LIMIT ?",
        (batch,),
    ).fetchall()
    sent = 0
    for row_id, event_id, topic, payload in rows:
        publish(Event(event_id=event_id, topic=topic, payload=json.loads(payload)))
        db.execute("UPDATE outbox SET published_at = ? WHERE id = ?", (now, row_id))
        sent += 1
    return sent


def prune(db: sqlite3.Connection, *, now: float, keep_seconds: float) -> int:
    """Delete published events older than the replay window; never unpublished ones."""
    cursor = db.execute(
        "DELETE FROM outbox WHERE published_at IS NOT NULL AND published_at < ?",
        (now - keep_seconds,),
    )
    return cursor.rowcount


def consume(db: sqlite3.Connection, event: Event, *, now: float) -> bool:
    """Apply an order event to the daily revenue projection once.

    Returns ``False`` for a duplicate. Keep inbox rows at least as long as the
    broker can redeliver or replay an event.
    """
    if event.topic != TOPIC_ORDER_PLACED:
        raise ValueError(f"unexpected topic {event.topic!r}")
    with transaction(db):
        cursor = db.execute(
            "INSERT OR IGNORE INTO inbox (event_id, processed_at) VALUES (?, ?)",
            (event.event_id, now),
        )
        if cursor.rowcount == 0:
            return False
        db.execute(
            "INSERT INTO revenue (day, total_cents) VALUES (?, ?)"
            " ON CONFLICT (day) DO UPDATE SET total_cents = total_cents + excluded.total_cents",
            (event.payload["day"], event.payload["total_cents"]),
        )
    return True
