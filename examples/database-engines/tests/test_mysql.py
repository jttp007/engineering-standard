"""MySQL behaviors cited by 05-databases/* and 14-technology-standards/databases/mysql.md."""

from __future__ import annotations

import threading
import uuid

import pymysql
import pytest
from pymysql.constants import ER

from conftest import docker_exec, require

CONTAINER = "es-db-mysql"


def connect(database: str | None = None, *, user: str = "root", password: str | None = None, **kw):
    return pymysql.connect(
        host="127.0.0.1",
        port=int(require("ES_MYSQL_PORT")),
        user=user,
        password=password if password is not None else require("ES_MYSQL_PASSWORD"),
        database=database,
        charset="utf8mb4",
        **kw,
    )


@pytest.fixture
def schema():
    name = f"t_{uuid.uuid4().hex[:12]}"
    with connect(autocommit=True) as c, c.cursor() as cur:
        cur.execute(f"CREATE DATABASE `{name}` CHARACTER SET utf8mb4")
    yield name
    with connect(autocommit=True) as c, c.cursor() as cur:
        cur.execute(f"DROP DATABASE `{name}`")


def test_defaults_are_innodb_repeatable_read_and_strict_mode(schema) -> None:
    with connect(schema) as c, c.cursor() as cur:
        cur.execute("SELECT @@transaction_isolation, @@default_storage_engine, @@sql_mode")
        isolation, engine, sql_mode = cur.fetchone()
    assert isolation == "REPEATABLE-READ"
    assert engine == "InnoDB"
    assert "STRICT_TRANS_TABLES" in sql_mode


def test_strict_mode_rejects_truncation_that_permissive_mode_accepts(schema) -> None:
    with connect(schema, autocommit=True) as c, c.cursor() as cur:
        cur.execute("CREATE TABLE country (code VARCHAR(2) NOT NULL)")
        with pytest.raises(pymysql.err.DataError) as exc:
            cur.execute("INSERT INTO country VALUES (%s)", ("USA",))
        assert exc.value.args[0] == ER.DATA_TOO_LONG
        # A session that clears sql_mode silently truncates and only warns. Never do this.
        cur.execute("SET SESSION sql_mode = ''")
        cur.execute("INSERT INTO country VALUES (%s)", ("USA",))
        cur.execute("SELECT code FROM country")
        assert cur.fetchone() == ("US",)


def test_default_collation_makes_unique_keys_case_and_accent_insensitive(schema) -> None:
    with connect(schema, autocommit=True) as c, c.cursor() as cur:
        cur.execute("SELECT @@collation_database")
        assert cur.fetchone()[0].startswith("utf8mb4_0900_ai_ci")
        cur.execute("CREATE TABLE account (handle VARCHAR(64) NOT NULL, UNIQUE KEY (handle))")
        cur.execute("INSERT INTO account VALUES (%s)", ("Jose",))
        with pytest.raises(pymysql.err.IntegrityError) as exc:
            cur.execute("INSERT INTO account VALUES (%s)", ("josé",))
        assert exc.value.args[0] == ER.DUP_ENTRY
        # Choose the collation deliberately where identity must be exact.
        cur.execute("CREATE TABLE token (value VARCHAR(64) COLLATE utf8mb4_bin NOT NULL, UNIQUE KEY (value))")
        cur.executemany("INSERT INTO token VALUES (%s)", [("Jose",), ("josé",), ("jose",)])


def test_select_for_update_serializes_read_modify_write(schema) -> None:
    with connect(schema, autocommit=True) as c, c.cursor() as cur:
        cur.execute("CREATE TABLE stock (sku VARCHAR(8) PRIMARY KEY, qty INT NOT NULL) ENGINE=InnoDB")
        cur.execute("INSERT INTO stock VALUES ('A', 10)")

    def sell() -> None:
        with connect(schema) as c, c.cursor() as cur:
            c.begin()
            cur.execute("SELECT qty FROM stock WHERE sku = 'A' FOR UPDATE")
            qty = cur.fetchone()[0]
            cur.execute("UPDATE stock SET qty = %s WHERE sku = 'A'", (qty - 1,))
            c.commit()

    threads = [threading.Thread(target=sell) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    with connect(schema) as c, c.cursor() as cur:
        cur.execute("SELECT qty FROM stock")
        assert cur.fetchone()[0] == 5


def test_application_user_cannot_change_schema(schema) -> None:
    user, password = f"app_{uuid.uuid4().hex[:8]}", uuid.uuid4().hex
    with connect(schema, autocommit=True) as c, c.cursor() as cur:
        cur.execute("CREATE TABLE note (id BIGINT PRIMARY KEY AUTO_INCREMENT, body TEXT NOT NULL)")
        cur.execute("CREATE USER %s@'%%' IDENTIFIED BY %s", (user, password))
        cur.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON `{schema}`.* TO %s@'%%'", (user,))
    try:
        with connect(schema, user=user, password=password, autocommit=True) as app, app.cursor() as cur:
            cur.execute("INSERT INTO note (body) VALUES (%s)", ("ok",))
            with pytest.raises(pymysql.err.OperationalError) as exc:
                cur.execute("DROP TABLE note")
            assert exc.value.args[0] == ER.TABLEACCESS_DENIED_ERROR
    finally:
        with connect(autocommit=True) as c, c.cursor() as cur:
            cur.execute("DROP USER %s@'%%'", (user,))


def test_mysqldump_single_transaction_restores_into_clean_schema(schema) -> None:
    with connect(schema, autocommit=True) as c, c.cursor() as cur:
        cur.execute(
            "CREATE TABLE ledger (id BIGINT PRIMARY KEY, amount_minor BIGINT NOT NULL, CHECK (amount_minor <> 0))"
        )
        cur.executemany("INSERT INTO ledger VALUES (%s, %s)", [(i, i * 10) for i in range(1, 1001)])

    password = require("ES_MYSQL_PASSWORD")
    dump = docker_exec(
        CONTAINER,
        "mysqldump",
        "-uroot",
        "--single-transaction",
        "--routines",
        "--triggers",
        "--set-gtid-purged=OFF",
        schema,
        secret_env={"MYSQL_PWD": password},
    )
    restored = f"{schema}_r"
    with connect(autocommit=True) as c, c.cursor() as cur:
        cur.execute(f"CREATE DATABASE `{restored}`")
    try:
        docker_exec(CONTAINER, "mysql", "-uroot", restored, stdin=dump, secret_env={"MYSQL_PWD": password})
        with connect(restored) as r, r.cursor() as cur:
            cur.execute("SELECT count(*), sum(amount_minor) FROM ledger")
            assert cur.fetchone() == (1000, 5005000)
            with pytest.raises(pymysql.err.OperationalError) as exc:
                cur.execute("INSERT INTO ledger VALUES (5000, 0)")
            assert exc.value.args[0] == 3819  # ER_CHECK_CONSTRAINT_VIOLATED
    finally:
        with connect(autocommit=True) as c, c.cursor() as cur:
            cur.execute(f"DROP DATABASE `{restored}`")


def test_repeatable_read_plain_read_still_loses_update(schema) -> None:
    """InnoDB REPEATABLE READ does not stop read-modify-write races on plain SELECTs."""
    with connect(schema, autocommit=True) as c, c.cursor() as cur:
        cur.execute("CREATE TABLE stock (sku VARCHAR(8) PRIMARY KEY, qty INT NOT NULL) ENGINE=InnoDB")
        cur.execute("INSERT INTO stock VALUES ('A', 10)")
    a, b = connect(schema), connect(schema)
    ca, cb = a.cursor(), b.cursor()
    a.begin()
    b.begin()
    ca.execute("SELECT qty FROM stock WHERE sku = 'A'")
    qa = ca.fetchone()[0]
    cb.execute("SELECT qty FROM stock WHERE sku = 'A'")
    qb = cb.fetchone()[0]
    ca.execute("UPDATE stock SET qty = %s WHERE sku = 'A'", (qa - 1,))
    a.commit()
    cb.execute("UPDATE stock SET qty = %s WHERE sku = 'A'", (qb - 1,))  # no error raised
    b.commit()
    ca.execute("SELECT qty FROM stock")
    assert ca.fetchone()[0] == 9  # two sales recorded as one
    a.close()
    b.close()


def test_explicit_online_ddl_algorithm_fails_instead_of_silently_copying(schema) -> None:
    with connect(schema, autocommit=True) as c, c.cursor() as cur:
        cur.execute("CREATE TABLE account (id BIGINT PRIMARY KEY, region VARCHAR(8)) ENGINE=InnoDB")
        cur.executemany("INSERT INTO account VALUES (%s, 'eu')", [(i,) for i in range(1, 1001)])
        # Adding a nullable column is an INSTANT (metadata-only) change.
        cur.execute("ALTER TABLE account ADD COLUMN plan VARCHAR(16) NULL, ALGORITHM=INSTANT")
        # Changing a column's data type needs a table copy; requesting INPLACE makes MySQL refuse
        # rather than quietly running a blocking copy.
        with pytest.raises(pymysql.err.OperationalError) as exc:
            cur.execute("ALTER TABLE account MODIFY region INT, ALGORITHM=INPLACE, LOCK=NONE")
        assert exc.value.args[0] == 1846, exc.value.args  # ER_ALTER_OPERATION_NOT_SUPPORTED_REASON
