from __future__ import annotations

import random
import sqlite3
from datetime import UTC, datetime

import pytest

from jobs import outbox
from jobs.outbox import Event

DAY = datetime(2026, 12, 4, tzinfo=UTC).timestamp()


class BrokerDown(Exception):
    pass


class Broker:
    """A fake broker. ``fail_before`` rejects a publish; ``lose_ack`` accepts it but
    raises anyway, as when the connection drops before the acknowledgement arrives."""

    def __init__(self) -> None:
        self.delivered: list[Event] = []
        self.fail_before: set[str] = set()
        self.lose_ack: set[str] = set()

    def publish(self, event: Event) -> None:
        if event.event_id in self.fail_before:
            self.fail_before.discard(event.event_id)
            raise BrokerDown(event.event_id)
        self.delivered.append(event)
        if event.event_id in self.lose_ack:
            self.lose_ack.discard(event.event_id)
            raise BrokerDown(f"ack lost for {event.event_id}")

    def ids(self) -> list[str]:
        return [event.event_id for event in self.delivered]


def count(db: sqlite3.Connection, table: str) -> int:
    return int(db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])  # noqa: S608


def revenue(db: sqlite3.Connection) -> dict[str, int]:
    return dict(db.execute("SELECT day, total_cents FROM revenue").fetchall())


def test_order_and_event_commit_together(db: sqlite3.Connection) -> None:
    outbox.place_order(db, "o1", 1500, event_id="e1", now=DAY)
    assert count(db, "orders") == 1
    row = db.execute("SELECT event_id, topic, payload, published_at FROM outbox").fetchone()
    assert row == (
        "e1",
        "order.placed.v1",
        '{"day": "2026-12-04", "order_id": "o1", "total_cents": 1500}',
        None,
    )


def test_order_rolls_back_when_its_event_cannot_be_written(db: sqlite3.Connection) -> None:
    outbox.place_order(db, "o1", 1500, event_id="e1", now=DAY)
    with pytest.raises(sqlite3.IntegrityError):
        outbox.place_order(db, "o2", 900, event_id="e1", now=DAY)
    assert count(db, "orders") == 1
    assert count(db, "outbox") == 1


def test_dual_write_loses_the_event_when_publish_fails(db: sqlite3.Connection) -> None:
    broker = Broker()
    broker.fail_before.add("e1")
    with pytest.raises(BrokerDown):
        outbox.place_order_dual_write(db, "o1", 1500, broker.publish, event_id="e1", now=DAY)
    assert count(db, "orders") == 1  # the order exists...
    assert broker.delivered == []  # ...and nothing will ever tell the consumers
    assert count(db, "outbox") == 0


def test_relay_publishes_in_order_and_marks_each_event(db: sqlite3.Connection) -> None:
    for n in range(3):
        outbox.place_order(db, f"o{n}", 100, event_id=f"e{n}", now=DAY)
    broker = Broker()
    assert outbox.relay(db, broker.publish, now=DAY + 1) == 3
    assert broker.ids() == ["e0", "e1", "e2"]
    assert outbox.relay(db, broker.publish, now=DAY + 2) == 0
    assert db.execute("SELECT DISTINCT published_at FROM outbox").fetchall() == [(DAY + 1,)]


def test_relay_respects_the_batch_size(db: sqlite3.Connection) -> None:
    for n in range(3):
        outbox.place_order(db, f"o{n}", 100, event_id=f"e{n}", now=DAY)
    broker = Broker()
    assert outbox.relay(db, broker.publish, now=DAY, batch=2) == 2
    assert broker.ids() == ["e0", "e1"]


def test_relay_stops_at_a_failure_to_keep_order(db: sqlite3.Connection) -> None:
    for n in range(3):
        outbox.place_order(db, f"o{n}", 100, event_id=f"e{n}", now=DAY)
    broker = Broker()
    broker.fail_before.add("e1")
    with pytest.raises(BrokerDown):
        outbox.relay(db, broker.publish, now=DAY)
    assert broker.ids() == ["e0"]
    assert outbox.relay(db, broker.publish, now=DAY) == 2
    assert broker.ids() == ["e0", "e1", "e2"]


def test_lost_acknowledgement_publishes_again_and_the_consumer_applies_once(
    db: sqlite3.Connection,
) -> None:
    outbox.place_order(db, "o1", 1500, event_id="e1", now=DAY)
    broker = Broker()
    broker.lose_ack.add("e1")
    with pytest.raises(BrokerDown):
        outbox.relay(db, broker.publish, now=DAY)
    assert outbox.relay(db, broker.publish, now=DAY) == 1
    assert broker.ids() == ["e1", "e1"]  # at-least-once: a duplicate on the wire
    applied = [outbox.consume(db, event, now=DAY) for event in broker.delivered]
    assert applied == [True, False]
    assert revenue(db) == {"2026-12-04": 1500}


def test_consumer_rejects_an_unknown_topic(db: sqlite3.Connection) -> None:
    with pytest.raises(ValueError, match="unexpected topic"):
        outbox.consume(db, Event("e1", "order.cancelled.v1", {}), now=DAY)
    assert count(db, "inbox") == 0


def test_prune_keeps_unpublished_and_recent_events(db: sqlite3.Connection) -> None:
    for n in range(3):
        outbox.place_order(db, f"o{n}", 100, event_id=f"e{n}", now=DAY)
    broker = Broker()
    outbox.relay(db, broker.publish, now=DAY, batch=1)
    outbox.relay(db, broker.publish, now=DAY + 500, batch=1)
    assert outbox.prune(db, now=DAY + 1000, keep_seconds=600) == 1
    remaining = db.execute("SELECT event_id, published_at FROM outbox ORDER BY id").fetchall()
    assert remaining == [("e1", DAY + 500), ("e2", None)]


@pytest.mark.parametrize("seed", range(5))
def test_unreliable_broker_still_yields_correct_totals(db: sqlite3.Connection, seed: int) -> None:
    rng = random.Random(seed)
    totals = {f"o{n}": rng.randint(1, 10_000) for n in range(20)}
    for n, (order_id, cents) in enumerate(totals.items()):
        outbox.place_order(db, order_id, cents, event_id=f"e{n}", now=DAY + 86_400 * (n % 3))
    broker = Broker()
    for n in range(20):
        if rng.random() < 0.3:
            broker.fail_before.add(f"e{n}")
        if rng.random() < 0.3:
            broker.lose_ack.add(f"e{n}")
    for _ in range(100):
        try:
            outbox.relay(db, broker.publish, now=DAY, batch=5)
        except BrokerDown:
            continue
        if (
            count(db, "outbox")
            == db.execute("SELECT COUNT(*) FROM outbox WHERE published_at IS NOT NULL").fetchone()[
                0
            ]
        ):
            break
    assert set(broker.ids()) == {f"e{n}" for n in range(20)}
    for event in broker.delivered:
        outbox.consume(db, event, now=DAY)
    assert sum(revenue(db).values()) == sum(totals.values())
    assert count(db, "inbox") == 20
