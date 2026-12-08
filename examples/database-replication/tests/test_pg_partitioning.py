"""Declarative partitioning in PostgreSQL: pruning, missing partitions, unique keys and retention."""

from __future__ import annotations

import json

import pytest
from psycopg import errors

from replab.pg import PRIMARY, PgCluster

MONTHS = ["2026-09", "2026-10", "2026-11", "2026-12"]


@pytest.fixture(scope="module")
def pg(docker_ready: None) -> PgCluster:
    cluster = PgCluster().up()
    yield cluster
    cluster.down()


@pytest.fixture
def conn(pg: PgCluster):
    with pg.connect(PRIMARY) as conn:
        conn.execute("DROP TABLE IF EXISTS events, events_2026_09_detached CASCADE")
        conn.execute(
            "CREATE TABLE events (tenant_id bigint NOT NULL, created_at timestamptz NOT NULL, "
            "kind text NOT NULL) PARTITION BY RANGE (created_at)"
        )
        for month in MONTHS:
            year, number = month.split("-")
            following = f"{int(year) + (number == '12')}-{int(number) % 12 + 1:02d}"
            conn.execute(
                f"CREATE TABLE events_{year}_{number} PARTITION OF events "
                f"FOR VALUES FROM ('{month}-01') TO ('{following}-01')"
            )
        conn.execute(
            "INSERT INTO events SELECT g % 50, timestamptz '2026-09-01' + g * interval '10 minutes', 'view' "
            "FROM generate_series(0, 17000) g"
        )
        conn.execute("ANALYZE events")
        yield conn


def scanned(conn, query: str, params: tuple = ()) -> list[str]:
    """The partitions a plan reads, from EXPLAIN (FORMAT JSON)."""
    plan = conn.execute(f"EXPLAIN (FORMAT JSON) {query}", params).fetchone()[0]
    plan = plan if isinstance(plan, list) else json.loads(plan)
    found: list[str] = []

    def walk(node: dict) -> None:
        if "Relation Name" in node:
            found.append(node["Relation Name"])
        for child in node.get("Plans", []):
            walk(child)

    walk(plan[0]["Plan"])
    return sorted(found)


def test_a_filter_on_the_partition_key_reads_one_partition(conn) -> None:
    query = "SELECT count(*) FROM events WHERE created_at >= '2026-11-03' AND created_at < '2026-11-04'"
    assert scanned(conn, query) == ["events_2026_11"]


def test_a_query_without_the_partition_key_reads_every_partition(conn) -> None:
    assert scanned(conn, "SELECT count(*) FROM events WHERE tenant_id = 7") == [
        "events_2026_09",
        "events_2026_10",
        "events_2026_11",
        "events_2026_12",
    ]


def test_a_function_on_the_key_defeats_pruning(conn) -> None:
    query = "SELECT count(*) FROM events WHERE date_trunc('day', created_at) = '2026-11-03'"
    assert len(scanned(conn, query)) == 4


def test_a_row_with_no_partition_is_rejected(conn) -> None:
    with pytest.raises(errors.CheckViolation, match='no partition of relation "events" found for row'):
        conn.execute("INSERT INTO events VALUES (1, '2027-01-05', 'view')")


def test_a_default_partition_catches_the_row_then_blocks_the_new_partition(conn) -> None:
    conn.execute("CREATE TABLE events_default PARTITION OF events DEFAULT")
    conn.execute("INSERT INTO events VALUES (1, '2027-01-05', 'view')")
    with pytest.raises(errors.CheckViolation, match="would be violated by some row"):
        conn.execute(
            "CREATE TABLE events_2027_01 PARTITION OF events FOR VALUES FROM ('2027-01-01') TO ('2027-02-01')"
        )


def test_a_unique_key_must_include_the_partition_key(conn) -> None:
    conn.execute("ALTER TABLE events ADD COLUMN id bigint GENERATED ALWAYS AS IDENTITY")
    with pytest.raises(errors.FeatureNotSupported, match="must include all partitioning columns"):
        conn.execute("ALTER TABLE events ADD PRIMARY KEY (id)")
    conn.execute("ALTER TABLE events ADD PRIMARY KEY (id, created_at)")


def test_retention_detaches_a_month_without_deleting_rows_one_by_one(conn) -> None:
    before = conn.execute("SELECT count(*) FROM events").fetchone()[0]
    old = conn.execute("SELECT count(*) FROM events_2026_09").fetchone()[0]
    conn.execute("ALTER TABLE events DETACH PARTITION events_2026_09 CONCURRENTLY")
    conn.execute("ALTER TABLE events_2026_09 RENAME TO events_2026_09_detached")
    assert conn.execute("SELECT count(*) FROM events").fetchone() == (before - old,)
    # The detached table still holds the month: archive it, then drop it.
    assert conn.execute("SELECT count(*) FROM events_2026_09_detached").fetchone() == (old,)
    conn.execute("DROP TABLE events_2026_09_detached")
