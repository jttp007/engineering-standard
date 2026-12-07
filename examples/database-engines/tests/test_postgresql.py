"""PostgreSQL behaviors cited by 05-databases/* and 14-technology-standards/databases/postgresql.md."""

from __future__ import annotations

import threading
import uuid

import psycopg
import pytest
from psycopg import errors, sql
from psycopg.conninfo import make_conninfo

from conftest import docker_exec, require

CONTAINER = "es-db-postgres"


@pytest.fixture
def admin_dsn() -> str:
    return require("ES_PG_DSN")


@pytest.fixture
def database(admin_dsn: str):
    """A fresh database per test, dropped afterwards."""
    name = f"t_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(admin_dsn, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    dsn = make_conninfo(admin_dsn, dbname=name)
    yield name, dsn
    with psycopg.connect(admin_dsn, autocommit=True) as admin:
        admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


def test_read_modify_write_loses_update_but_atomic_and_versioned_updates_do_not(database) -> None:
    _, dsn = database
    with psycopg.connect(dsn, autocommit=True) as c:
        c.execute(
            "CREATE TABLE stock (sku text PRIMARY KEY, qty int NOT NULL CHECK (qty >= 0), version int NOT NULL)"
        )
        c.execute("INSERT INTO stock VALUES ('A', 10, 1)")

    a = psycopg.connect(dsn)
    b = psycopg.connect(dsn)
    # Both sessions read 10 under the default READ COMMITTED, then write back their own result.
    qa = a.execute("SELECT qty FROM stock WHERE sku = 'A'").fetchone()[0]
    qb = b.execute("SELECT qty FROM stock WHERE sku = 'A'").fetchone()[0]
    a.execute("UPDATE stock SET qty = %s WHERE sku = 'A'", (qa - 1,))
    a.commit()
    b.execute("UPDATE stock SET qty = %s WHERE sku = 'A'", (qb - 1,))
    b.commit()
    assert a.execute("SELECT qty FROM stock").fetchone()[0] == 9  # two sales, one decrement: lost update
    a.commit()

    # Fix 1: a single atomic statement; the row lock serializes the two decrements.
    a.execute("UPDATE stock SET qty = qty - 1 WHERE sku = 'A' AND qty >= 1")
    # b blocks on a's row lock, then re-reads the committed row before applying its decrement.
    blocked = threading.Thread(
        target=lambda: (b.execute("UPDATE stock SET qty = qty - 1 WHERE sku = 'A' AND qty >= 1"), b.commit())
    )
    blocked.start()
    blocked.join(timeout=1)
    assert blocked.is_alive(), "second writer waits for the first writer's row lock"
    a.commit()
    blocked.join(timeout=10)
    assert a.execute("SELECT qty FROM stock").fetchone()[0] == 7
    a.commit()

    # Fix 2: optimistic concurrency; the stale writer matches zero rows and must report a conflict.
    va = a.execute("SELECT version FROM stock WHERE sku = 'A'").fetchone()[0]
    vb = b.execute("SELECT version FROM stock WHERE sku = 'A'").fetchone()[0]
    a.commit()
    b.commit()
    r1 = a.execute(
        "UPDATE stock SET qty = qty - 1, version = version + 1 WHERE sku = 'A' AND version = %s", (va,)
    )
    a.commit()
    r2 = b.execute(
        "UPDATE stock SET qty = qty - 1, version = version + 1 WHERE sku = 'A' AND version = %s", (vb,)
    )
    b.commit()
    assert (r1.rowcount, r2.rowcount) == (1, 0)
    a.close()
    b.close()


def _on_call_setup(dsn: str) -> None:
    with psycopg.connect(dsn, autocommit=True) as c:
        c.execute("CREATE TABLE on_call (doctor text PRIMARY KEY, on_call boolean NOT NULL)")
        c.execute("INSERT INTO on_call VALUES ('alice', true), ('bob', true)")


def _go_off_call(dsn: str, isolation: str, doctor: str, barrier: threading.Barrier, outcome: dict) -> None:
    with psycopg.connect(dsn) as c:
        c.execute(f"SET TRANSACTION ISOLATION LEVEL {isolation}")
        try:
            # Invariant: at least one doctor stays on call. Each transaction checks, then writes another row.
            count = c.execute("SELECT count(*) FROM on_call WHERE on_call").fetchone()[0]
            barrier.wait()
            if count >= 2:
                c.execute("UPDATE on_call SET on_call = false WHERE doctor = %s", (doctor,))
            barrier.wait()
            c.commit()
            outcome[doctor] = "committed"
        except errors.SerializationFailure:
            c.rollback()
            outcome[doctor] = "serialization_failure"


@pytest.mark.parametrize(
    ("isolation", "expect_on_call"),
    [("REPEATABLE READ", 0), ("SERIALIZABLE", 1)],
)
def test_write_skew_allowed_by_snapshot_isolation_prevented_by_serializable(
    database, isolation, expect_on_call
) -> None:
    _, dsn = database
    _on_call_setup(dsn)
    barrier = threading.Barrier(2, timeout=10)
    outcome: dict[str, str] = {}
    threads = [
        threading.Thread(target=_go_off_call, args=(dsn, isolation, name, barrier, outcome))
        for name in ("alice", "bob")
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    with psycopg.connect(dsn) as c:
        on_call = c.execute("SELECT count(*) FROM on_call WHERE on_call").fetchone()[0]
    assert on_call == expect_on_call
    if isolation == "SERIALIZABLE":
        # One transaction is aborted with SQLSTATE 40001; the caller retries the whole transaction.
        assert sorted(outcome.values()) == ["committed", "serialization_failure"]


def test_row_level_security_isolates_tenants_for_non_owner_role(database) -> None:
    _, dsn = database
    role = f"app_{uuid.uuid4().hex[:8]}"
    password = uuid.uuid4().hex
    with psycopg.connect(dsn, autocommit=True) as owner:
        owner.execute(
            sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(sql.Identifier(role), sql.Literal(password))
        )
        owner.execute(
            "CREATE TABLE note (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, tenant_id text NOT NULL, body text NOT NULL)"
        )
        owner.execute("ALTER TABLE note ENABLE ROW LEVEL SECURITY")
        owner.execute(
            "CREATE POLICY tenant_isolation ON note "
            "USING (tenant_id = current_setting('app.tenant_id', true)) "
            "WITH CHECK (tenant_id = current_setting('app.tenant_id', true))"
        )
        owner.execute(sql.SQL("GRANT SELECT, INSERT ON note TO {}").format(sql.Identifier(role)))
        owner.execute("INSERT INTO note (tenant_id, body) VALUES ('t1', 'one'), ('t2', 'two')")
        # The table owner bypasses RLS unless FORCE ROW LEVEL SECURITY is set.
        assert owner.execute("SELECT count(*) FROM note").fetchone()[0] == 2

    app_dsn = make_conninfo(dsn, user=role, password=password)
    with psycopg.connect(app_dsn) as app:
        # set_config(..., true) is transaction-scoped, so a pooled connection cannot leak the tenant.
        app.execute("SELECT set_config('app.tenant_id', %s, true)", ("t1",))
        assert app.execute("SELECT body FROM note").fetchall() == [("one",)]
        with pytest.raises(errors.InsufficientPrivilege, match="row-level security"):
            app.execute("INSERT INTO note (tenant_id, body) VALUES ('t2', 'forged')")
        app.rollback()
        # Without a tenant setting, the policy matches no rows (fails closed).
        assert app.execute("SELECT count(*) FROM note").fetchone()[0] == 0
        # Least privilege: the application role cannot change schema.
        with pytest.raises(errors.InsufficientPrivilege):
            app.execute("DROP TABLE note")
        app.rollback()
    with psycopg.connect(dsn, autocommit=True) as owner:
        owner.execute("DROP TABLE note")
        owner.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(role)))


def test_online_index_and_constraint_patterns(database) -> None:
    _, dsn = database
    with psycopg.connect(dsn, autocommit=True) as c:
        c.execute(
            "CREATE TABLE orders (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, customer_id bigint, total_minor bigint NOT NULL)"
        )
        c.execute(
            "INSERT INTO orders (customer_id, total_minor) SELECT g % 5000, g FROM generate_series(1, 50000) g"
        )
        c.execute("ANALYZE orders")
        plan = "\n".join(r[0] for r in c.execute("EXPLAIN SELECT * FROM orders WHERE customer_id = 42"))
        assert "Seq Scan" in plan

        # Fail fast instead of queueing behind a long lock and blocking all later traffic.
        c.execute("SET lock_timeout = '2s'")
        c.execute("CREATE INDEX CONCURRENTLY orders_customer_id_idx ON orders (customer_id)")
        plan = "\n".join(r[0] for r in c.execute("EXPLAIN SELECT * FROM orders WHERE customer_id = 42"))
        assert "orders_customer_id_idx" in plan

        # A CHECK added NOT VALID takes a brief lock and skips the full scan; VALIDATE scans
        # with a weaker lock that allows reads and writes to continue.
        c.execute("ALTER TABLE orders ADD CONSTRAINT orders_total_nonneg CHECK (total_minor >= 0) NOT VALID")
        c.execute("ALTER TABLE orders VALIDATE CONSTRAINT orders_total_nonneg")
        with pytest.raises(errors.CheckViolation):
            c.execute("INSERT INTO orders (customer_id, total_minor) VALUES (1, -5)")

    with psycopg.connect(dsn) as c:
        with pytest.raises(errors.ActiveSqlTransaction):
            c.execute("CREATE INDEX CONCURRENTLY orders_total_idx ON orders (total_minor)")


def test_explain_analyze_executes_the_statement(database) -> None:
    _, dsn = database
    with psycopg.connect(dsn) as c:
        c.execute("CREATE TABLE t (n int)")
        c.execute("EXPLAIN (ANALYZE, BUFFERS) INSERT INTO t VALUES (1)")
        assert c.execute("SELECT count(*) FROM t").fetchone()[0] == 1  # the insert really ran
        c.rollback()  # wrap data-changing EXPLAIN ANALYZE in a transaction you roll back


def test_pg_dump_custom_format_restores_into_clean_database(admin_dsn: str, database) -> None:
    name, dsn = database
    with psycopg.connect(dsn, autocommit=True) as c:
        c.execute(
            "CREATE TABLE ledger (id bigint PRIMARY KEY, amount_minor bigint NOT NULL CHECK (amount_minor <> 0))"
        )
        c.execute("INSERT INTO ledger SELECT g, g * 10 FROM generate_series(1, 1000) g")

    archive = docker_exec(CONTAINER, "pg_dump", "-U", "postgres", "--format=custom", name)
    restored = f"{name}_restore"
    with psycopg.connect(admin_dsn, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(restored)))
    try:
        docker_exec(
            CONTAINER, "pg_restore", "-U", "postgres", "--exit-on-error", "-d", restored, stdin=archive
        )
        rdsn = make_conninfo(admin_dsn, dbname=restored)
        with psycopg.connect(rdsn) as r:
            assert r.execute("SELECT count(*), sum(amount_minor) FROM ledger").fetchone() == (1000, 5005000)
            with pytest.raises(errors.CheckViolation):  # constraints survive the round trip
                r.execute("INSERT INTO ledger VALUES (5000, 0)")
    finally:
        with psycopg.connect(admin_dsn, autocommit=True) as admin:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(restored)))


def test_repeatable_read_aborts_second_writer_of_same_row(database) -> None:
    _, dsn = database
    with psycopg.connect(dsn, autocommit=True) as c:
        c.execute("CREATE TABLE stock (sku text PRIMARY KEY, qty int NOT NULL)")
        c.execute("INSERT INTO stock VALUES ('A', 10)")
    a, b = psycopg.connect(dsn), psycopg.connect(dsn)
    for conn in (a, b):
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
    qa = a.execute("SELECT qty FROM stock").fetchone()[0]
    qb = b.execute("SELECT qty FROM stock").fetchone()[0]
    a.execute("UPDATE stock SET qty = %s", (qa - 1,))
    a.commit()
    with pytest.raises(errors.SerializationFailure):  # "could not serialize access due to concurrent update"
        b.execute("UPDATE stock SET qty = %s", (qb - 1,))
    b.rollback()
    a.close()
    b.close()


def test_not_null_can_be_added_without_long_scan_lock(database) -> None:
    """Add NOT NULL in two steps: a NOT VALID constraint, then VALIDATE (PostgreSQL 18+)."""
    _, dsn = database
    with psycopg.connect(dsn, autocommit=True) as c:
        c.execute("CREATE TABLE account (id bigint PRIMARY KEY, region text)")
        c.execute("INSERT INTO account SELECT g, 'eu' FROM generate_series(1, 1000) g")
        # Adding a column with a constant default is a metadata-only change (no table rewrite).
        before = c.execute("SELECT pg_relation_filenode('account')").fetchone()[0]
        c.execute("ALTER TABLE account ADD COLUMN plan text NOT NULL DEFAULT 'free'")
        assert c.execute("SELECT pg_relation_filenode('account')").fetchone()[0] == before
        # Changing a column type does rewrite the table.
        c.execute("ALTER TABLE account ALTER COLUMN id TYPE numeric")
        assert c.execute("SELECT pg_relation_filenode('account')").fetchone()[0] != before

        c.execute("ALTER TABLE account ADD CONSTRAINT account_region_nn NOT NULL region NOT VALID")
        c.execute("ALTER TABLE account VALIDATE CONSTRAINT account_region_nn")
        with pytest.raises(errors.NotNullViolation):
            c.execute("INSERT INTO account (id, region) VALUES (5000, NULL)")
