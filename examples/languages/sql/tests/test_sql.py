"""Executable evidence for the SQL guide, using SQLite from the Python standard library."""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]


def named_queries() -> dict[str, str]:
    text = (HERE / "queries.sql").read_text(encoding="utf-8")
    parts = re.split(r"^-- name: (\w+)\n", text, flags=re.M)
    return {parts[i]: parts[i + 1].strip() for i in range(1, len(parts), 2)}


Q = named_queries()


def connect() -> sqlite3.Connection:
    """Foreign keys are off by default in SQLite, per connection, and the PRAGMA is ignored inside a
    transaction. With autocommit=False a transaction is always open, so set it first."""
    con = sqlite3.connect(":memory:", autocommit=True)
    con.execute("PRAGMA foreign_keys = ON")
    con.autocommit = False
    return con


@pytest.fixture
def db() -> Iterator[sqlite3.Connection]:
    con = connect()
    con.executescript((HERE / "schema.sql").read_text(encoding="utf-8"))
    con.executemany(
        "INSERT INTO account (id, email, role, manager_id) VALUES (?, ?, ?, ?)",
        [
            (1, "ada@example.com", "member", None),
            (2, "bob@example.com", "viewer", 1),
            (3, "cy@example.com", "member", 1),
        ],
    )
    con.executemany(
        "INSERT INTO payment (account_id, amount_cents, paid_on) VALUES (?, ?, ?)",
        [(1, 1000, "2026-01-01"), (1, 250, "2026-02-01"), (2, 99, "2026-01-15")],
    )
    con.commit()
    yield con
    con.close()


def test_every_published_query_parses(db: sqlite3.Connection) -> None:
    assert set(Q) == {
        "payments_per_account",
        "running_total",
        "accounts_without_manager_not_exists",
        "accounts_without_manager_not_in",
        "page_after",
        "upsert_role",
    }
    for name, sql in Q.items():
        db.execute(
            "EXPLAIN " + sql, {"after_id": 0, "page_size": 1, "email": "x@y.z", "role": "member"}
        )
        assert name


def test_bound_parameters_keep_hostile_input_as_data(db: sqlite3.Connection) -> None:
    hostile = "nobody@example.com' OR '1'='1"
    rows = db.execute("SELECT email FROM account WHERE email = ?", (hostile,)).fetchall()
    assert rows == []
    # The same value spliced into the SQL text returns every account: this is SQL injection.
    leaked = db.execute(f"SELECT email FROM account WHERE email = '{hostile}'").fetchall()
    assert len(leaked) == 3


def test_left_join_and_count_column(db: sqlite3.Connection) -> None:
    rows = db.execute(Q["payments_per_account"]).fetchall()
    assert rows == [
        ("ada@example.com", 2, 1250),
        ("bob@example.com", 1, 99),
        ("cy@example.com", 0, 0),
    ]


def test_null_is_not_equal_to_null(db: sqlite3.Connection) -> None:
    assert db.execute(
        "SELECT NULL = NULL, NULL IS NULL, NULL IS NOT DISTINCT FROM NULL"
    ).fetchone() == (None, 1, 1)


def test_not_in_with_a_null_in_the_subquery_returns_nothing(db: sqlite3.Connection) -> None:
    assert db.execute(Q["accounts_without_manager_not_in"]).fetchall() == []
    assert db.execute(Q["accounts_without_manager_not_exists"]).fetchall() == [
        ("bob@example.com",),
        ("cy@example.com",),
    ]


def test_integer_division_truncates(db: sqlite3.Connection) -> None:
    assert db.execute("SELECT 1 / 2, 1.0 / 2, CAST(1 AS REAL) / 2").fetchone() == (0, 0.5, 0.5)


def test_constraints_reject_bad_rows(db: sqlite3.Connection) -> None:
    bad = [
        ("INSERT INTO account (email, role) VALUES ('ada@example.com', 'member')", "UNIQUE"),
        ("INSERT INTO account (email, role) VALUES ('new@example.com', 'admin')", "CHECK"),
        (
            "INSERT INTO payment (account_id, amount_cents, paid_on) VALUES (99, 1, '2026-01-01')",
            "FOREIGN KEY",
        ),
        (
            "INSERT INTO payment (account_id, amount_cents, paid_on) VALUES (1, 0, '2026-01-01')",
            "CHECK",
        ),
        (
            "INSERT INTO payment (account_id, amount_cents, paid_on) VALUES (1, 1, '2026-02-30')",
            "CHECK",
        ),
        (
            "INSERT INTO payment (account_id, amount_cents, paid_on) "
            "VALUES (1, 'twelve', '2026-01-01')",
            "INTEGER",
        ),
    ]
    for sql, reason in bad:
        with pytest.raises(sqlite3.IntegrityError, match=reason):
            db.execute(sql)
        db.rollback()


def test_strict_tables_still_convert_lossless_text(db: sqlite3.Connection) -> None:
    # STRICT rejects 'twelve' but stores the text '12' as the integer 12.
    # Validate types in the application too.
    db.execute(
        "INSERT INTO payment (account_id, amount_cents, paid_on) VALUES (1, '12', '2026-03-01')"
    )
    assert db.execute(
        "SELECT typeof(amount_cents) FROM payment WHERE paid_on = '2026-03-01'"
    ).fetchone() == ("integer",)


def test_foreign_keys_are_off_unless_enabled_per_connection() -> None:
    con = sqlite3.connect(":memory:", autocommit=False)
    con.executescript((HERE / "schema.sql").read_text(encoding="utf-8"))
    con.execute(
        "INSERT INTO payment (account_id, amount_cents, paid_on) VALUES (99, 1, '2026-01-01')"
    )
    assert con.execute("SELECT count(*) FROM payment").fetchone() == (1,)
    con.close()


def test_the_foreign_keys_pragma_is_ignored_inside_a_transaction() -> None:
    # autocommit=False opens a transaction at once, so the PRAGMA is a silent no-op.
    con = sqlite3.connect(":memory:", autocommit=False)
    con.execute("PRAGMA foreign_keys = ON")
    assert con.execute("PRAGMA foreign_keys").fetchone() == (0,)
    con.close()
    assert connect().execute("PRAGMA foreign_keys").fetchone() == (1,)


def test_a_failed_transaction_leaves_no_partial_write(db: sqlite3.Connection) -> None:
    def transfer() -> None:
        with db:  # commits on success, rolls back on exception
            db.execute("INSERT INTO account (email) VALUES ('dee@example.com')")
            db.execute("INSERT INTO account (email) VALUES ('ada@example.com')")  # duplicate

    with pytest.raises(sqlite3.IntegrityError):
        transfer()
    assert db.execute(
        "SELECT count(*) FROM account WHERE email = 'dee@example.com'"
    ).fetchone() == (0,)


def test_window_function_running_total(db: sqlite3.Connection) -> None:
    rows = db.execute(Q["running_total"]).fetchall()
    assert [r[3] for r in rows] == [1000, 1250, 99]


def test_keyset_pagination_is_stable_when_rows_are_inserted(db: sqlite3.Connection) -> None:
    first = db.execute(Q["page_after"], {"after_id": 0, "page_size": 2}).fetchall()
    db.execute(
        "INSERT INTO account (id, email) VALUES (0, 'aaa@example.com')"
    )  # lands before the cursor
    second = db.execute(Q["page_after"], {"after_id": first[-1][0], "page_size": 2}).fetchall()
    assert [r[0] for r in first + second] == [1, 2, 3]


def test_upsert_updates_in_place(db: sqlite3.Connection) -> None:
    db.execute(Q["upsert_role"], {"email": "ada@example.com", "role": "viewer"})
    db.execute(Q["upsert_role"], {"email": "new@example.com", "role": "member"})
    assert db.execute(
        "SELECT email, role FROM account "
        "WHERE email IN ('ada@example.com', 'new@example.com') ORDER BY email"
    ).fetchall() == [("ada@example.com", "viewer"), ("new@example.com", "member")]


def test_queries_use_the_intended_index(db: sqlite3.Connection) -> None:
    plan = db.execute(
        "EXPLAIN QUERY PLAN SELECT * FROM payment WHERE account_id = ? AND paid_on >= ?",
        (1, "2026-01-01"),
    ).fetchall()
    assert any("payment_account_paid_on" in str(row) for row in plan)
