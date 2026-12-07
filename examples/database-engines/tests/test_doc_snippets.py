"""Run the SQL examples published in 05-databases/*.md, so the pages cannot drift from working SQL."""

from __future__ import annotations

import re
import uuid
from pathlib import Path

import psycopg
import pytest
from psycopg import errors, sql
from psycopg.conninfo import make_conninfo

from conftest import require

DOCS = Path(__file__).resolve().parents[3] / "05-databases"


def sql_blocks(page: str) -> list[str]:
    return re.findall(r"```sql\n(.*?)```", (DOCS / page).read_text(encoding="utf-8"), flags=re.S)


def statements(block: str) -> list[str]:
    """Split a simple SQL block (no functions or quoted semicolons) into statements."""
    lines = [line.split("--", 1)[0] for line in block.splitlines()]
    return [s.strip() for s in "\n".join(lines).split(";") if s.strip()]


@pytest.fixture
def dsn():
    admin = require("ES_PG_DSN")
    name = f"doc_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(admin, autocommit=True) as c:
        c.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    yield make_conninfo(admin, dbname=name)
    with psycopg.connect(admin, autocommit=True) as c:
        c.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))


def test_published_schema_index_and_migration_run_on_postgresql(dsn) -> None:
    schema = sql_blocks("data-modeling-and-integrity.md")[0]
    keyset = sql_blocks("indexing-and-query-performance.md")[0]
    migration = sql_blocks("migrations-and-schema-evolution.md")[0]
    index_ddl, keyset_query = keyset.split("\n\n", 1)

    with psycopg.connect(dsn, autocommit=True) as c:
        c.execute(schema)
        c.execute(index_ddl)
        c.execute("INSERT INTO customer (tenant_id, email) VALUES ('t1', 'a@example.test')")
        c.execute(
            "INSERT INTO invoice (tenant_id, customer_id, amount_minor, currency) VALUES ('t1', 1, 100, 'EUR')"
        )
        rows = c.execute(
            keyset_query.replace("$1", "%s").replace("$2", "%s").replace("$3", "%s"),
            ("t1", "2999-01-01T00:00:00Z", 0),
        ).fetchall()
        assert len(rows) == 1

        with pytest.raises(errors.ForeignKeyViolation):  # composite FK blocks cross-tenant reference
            c.execute(
                "INSERT INTO invoice (tenant_id, customer_id, amount_minor, currency) VALUES ('t2', 1, 1, 'EUR')"
            )
        with pytest.raises(errors.CheckViolation):
            c.execute(
                "INSERT INTO invoice (tenant_id, customer_id, amount_minor, currency) VALUES ('t1', 1, 1, 'eur')"
            )

        c.execute("CREATE TABLE billing_account (id bigint PRIMARY KEY)")
        c.execute("INSERT INTO billing_account VALUES (1)")
        expand, contract = migration.split("-- Backfill in batches from application code or a job, then:")
        for statement in statements(expand):  # CONCURRENTLY must run outside a transaction block
            c.execute(statement)
        c.execute("UPDATE invoice SET billing_account_id = 1")
        for statement in statements(contract):
            c.execute(statement)
        with pytest.raises(errors.NotNullViolation):
            c.execute(
                "INSERT INTO invoice (tenant_id, customer_id, amount_minor, currency) VALUES ('t1', 1, 1, 'EUR')"
            )
