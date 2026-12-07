"""SQLite behaviors cited by 14-technology-standards/databases/sqlite.md.

Runs with the Python standard library only; no server is needed.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest


def connect(path: Path, *, busy_timeout_ms: int = 5000) -> sqlite3.Connection:
    """Per-connection setup the SQLite guide requires. These PRAGMAs are not persisted
    in the file (except journal_mode=WAL), so every new connection must apply them."""
    conn = sqlite3.connect(path, isolation_level=None)  # explicit BEGIN/COMMIT below
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute(f"PRAGMA busy_timeout = {int(busy_timeout_ms)}")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


SCHEMA = """
CREATE TABLE customer (
    id INTEGER PRIMARY KEY,
    email TEXT NOT NULL UNIQUE
) STRICT;
CREATE TABLE invoice (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customer(id) ON DELETE RESTRICT,
    amount_minor INTEGER NOT NULL CHECK (amount_minor >= 0),
    currency TEXT NOT NULL CHECK (length(currency) = 3)
) STRICT;
"""


@pytest.fixture
def db(tmp_path: Path) -> sqlite3.Connection:
    conn = connect(tmp_path / "app.sqlite3")
    conn.executescript(SCHEMA)
    yield conn
    conn.close()


def test_foreign_keys_are_off_unless_enabled_per_connection(tmp_path: Path, db) -> None:
    raw = sqlite3.connect(tmp_path / "app.sqlite3")  # no PRAGMA foreign_keys
    assert raw.execute("PRAGMA foreign_keys").fetchone()[0] == 0
    raw.execute("INSERT INTO invoice (customer_id, amount_minor, currency) VALUES (999, 1, 'EUR')")
    raw.commit()  # orphan row accepted: the constraint was declared but not enforced
    raw.close()

    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
        db.execute("INSERT INTO invoice (customer_id, amount_minor, currency) VALUES (998, 1, 'EUR')")
    orphans = db.execute("PRAGMA foreign_key_check").fetchall()
    assert len(orphans) == 1, "foreign_key_check finds rows written by a misconfigured connection"


def test_strict_table_rejects_wrong_type_but_ordinary_table_coerces(db) -> None:
    with pytest.raises(sqlite3.IntegrityError, match="cannot store TEXT value in INTEGER column"):
        db.execute("INSERT INTO customer (email) VALUES ('a@example.test')")
        db.execute("INSERT INTO invoice (customer_id, amount_minor, currency) VALUES (1, 'abc', 'EUR')")

    db.execute("CREATE TABLE loose (n INTEGER)")
    db.execute("INSERT INTO loose (n) VALUES ('not a number')")
    assert db.execute("SELECT typeof(n) FROM loose").fetchone()[0] == "text"


def test_parameterized_query_treats_input_as_data(db) -> None:
    db.execute("INSERT INTO customer (email) VALUES (?)", ("a@example.test",))
    hostile = "x' OR '1'='1"
    rows = db.execute("SELECT id FROM customer WHERE email = ?", (hostile,)).fetchall()
    assert rows == []


def test_wal_allows_readers_during_write_but_only_one_writer(tmp_path: Path, db) -> None:
    db.execute("INSERT INTO customer (email) VALUES ('a@example.test')")
    writer2 = connect(tmp_path / "app.sqlite3", busy_timeout_ms=100)
    reader = connect(tmp_path / "app.sqlite3")

    db.execute("BEGIN IMMEDIATE")
    db.execute("INSERT INTO customer (email) VALUES ('b@example.test')")
    # A reader still sees the last committed snapshot while the write is open.
    assert reader.execute("SELECT count(*) FROM customer").fetchone()[0] == 1
    with pytest.raises(sqlite3.OperationalError, match="locked"):
        writer2.execute("BEGIN IMMEDIATE")
    db.execute("COMMIT")
    assert reader.execute("SELECT count(*) FROM customer").fetchone()[0] == 2
    writer2.close()
    reader.close()


def test_online_backup_produces_consistent_restorable_copy(tmp_path: Path, db) -> None:
    db.execute("INSERT INTO customer (email) VALUES ('a@example.test')")
    db.execute("INSERT INTO invoice (customer_id, amount_minor, currency) VALUES (1, 1250, 'EUR')")
    backup_path = tmp_path / "backup.sqlite3"
    target = sqlite3.connect(backup_path)
    db.backup(target)  # sqlite3 online backup API; safe while the source is in use
    target.close()

    restored = connect(backup_path)
    assert restored.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert restored.execute("PRAGMA foreign_key_check").fetchall() == []
    assert restored.execute("SELECT sum(amount_minor) FROM invoice").fetchone()[0] == 1250
    restored.close()


def test_restrict_prevents_deleting_referenced_parent(db) -> None:
    db.execute("INSERT INTO customer (email) VALUES ('a@example.test')")
    db.execute("INSERT INTO invoice (customer_id, amount_minor, currency) VALUES (1, 100, 'USD')")
    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
        db.execute("DELETE FROM customer WHERE id = 1")


def test_expand_backfill_contract_migration(db) -> None:
    """Rename customer.email to customer.contact_email without breaking old readers mid-deploy."""
    db.execute("INSERT INTO customer (email) VALUES ('a@example.test')")
    # Expand: add the new nullable column; old code keeps writing email.
    db.execute("ALTER TABLE customer ADD COLUMN contact_email TEXT")
    # Backfill in bounded batches (one batch here) inside short transactions.
    db.execute("BEGIN")
    db.execute(
        "UPDATE customer SET contact_email = email "
        "WHERE contact_email IS NULL AND id IN (SELECT id FROM customer WHERE contact_email IS NULL LIMIT 1000)"
    )
    db.execute("COMMIT")
    assert db.execute("SELECT count(*) FROM customer WHERE contact_email IS NULL").fetchone()[0] == 0
    # Contract happens in a later release, after no deployed version reads or writes email.
    db.execute("CREATE UNIQUE INDEX customer_contact_email_uq ON customer(contact_email)")
    db.execute("DROP INDEX IF EXISTS customer_email_uq")


def test_query_plan_uses_index_for_predicate(db) -> None:
    plan = " ".join(
        row[3] for row in db.execute("EXPLAIN QUERY PLAN SELECT id FROM invoice WHERE customer_id = ?", (1,))
    )
    assert "SCAN invoice" in plan  # no index on the foreign key column yet
    db.execute("CREATE INDEX invoice_customer_id_idx ON invoice(customer_id)")
    plan = " ".join(
        row[3] for row in db.execute("EXPLAIN QUERY PLAN SELECT id FROM invoice WHERE customer_id = ?", (1,))
    )
    assert (
        "USING COVERING INDEX invoice_customer_id_idx" in plan
        or "USING INDEX invoice_customer_id_idx" in plan
    )
