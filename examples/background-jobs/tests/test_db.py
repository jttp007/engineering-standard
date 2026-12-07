from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from jobs.db import connect, transaction


def test_connection_uses_write_ahead_logging(db: sqlite3.Connection) -> None:
    assert db.execute("PRAGMA journal_mode").fetchone() == ("wal",)
    assert db.execute("PRAGMA foreign_keys").fetchone() == (1,)


def test_connect_twice_keeps_existing_rows(path: Path, db: sqlite3.Connection) -> None:
    db.execute("INSERT INTO orders (id, total_cents) VALUES ('o1', 100)")
    again = connect(path)
    try:
        assert again.execute("SELECT COUNT(*) FROM orders").fetchone() == (1,)
    finally:
        again.close()


def test_transaction_commits_on_success(db: sqlite3.Connection) -> None:
    with transaction(db):
        db.execute("INSERT INTO orders (id, total_cents) VALUES ('o1', 100)")
    assert db.execute("SELECT COUNT(*) FROM orders").fetchone() == (1,)
    assert not db.in_transaction


@pytest.mark.parametrize("error", [ValueError("bad"), KeyboardInterrupt()])
def test_transaction_rolls_back_on_any_exception(
    db: sqlite3.Connection, error: BaseException
) -> None:
    def place_then_fail() -> None:
        with transaction(db):
            db.execute("INSERT INTO orders (id, total_cents) VALUES ('o1', 100)")
            raise error

    with pytest.raises(type(error)):
        place_then_fail()
    assert db.execute("SELECT COUNT(*) FROM orders").fetchone() == (0,)
    assert not db.in_transaction


def test_begin_immediate_takes_the_write_lock_up_front(
    db: sqlite3.Connection, other: sqlite3.Connection
) -> None:
    other.execute("PRAGMA busy_timeout = 0")
    with transaction(db):
        with pytest.raises(sqlite3.OperationalError, match="locked"):
            other.execute("BEGIN IMMEDIATE")
        # Readers are not blocked in WAL mode; they see the last committed state.
        assert other.execute("SELECT COUNT(*) FROM jobs").fetchone() == (0,)
