"""Failover with asynchronous replication: what is lost, and why the old primary must be fenced.

Each test builds a fresh primary and standby, because failover changes the topology.
"""

from __future__ import annotations

import pytest
from psycopg import errors

from replab.docker import docker
from replab.pg import NETWORK, PRIMARY, STANDBY, PgCluster, wait_for_replay


@pytest.fixture
def pg(docker_ready: None) -> PgCluster:
    cluster = PgCluster().up()
    with cluster.connect(PRIMARY) as conn:
        conn.execute("CREATE TABLE orders (id bigint PRIMARY KEY, note text NOT NULL)")
        conn.execute("INSERT INTO orders VALUES (1, 'replicated before the failure')")
        lsn = str(conn.execute("SELECT pg_current_wal_lsn()").fetchone()[0])
    with cluster.connect(STANDBY) as standby:
        wait_for_replay(standby, lsn)
    yield cluster
    cluster.down()


def timeline(conn) -> int:
    return conn.execute("SELECT timeline_id FROM pg_control_checkpoint()").fetchone()[0]


def promote_standby(pg: PgCluster) -> None:
    with pg.connect(STANDBY) as conn:
        assert conn.execute("SELECT pg_promote(wait => true)").fetchone() == (True,)
        conn.execute("CHECKPOINT")  # so pg_control reports the new timeline at once


def test_async_failover_loses_commits_the_client_saw_succeed(pg: PgCluster) -> None:
    # A network partition cuts the standby off. (Pausing it is not enough: WAL already sent waits
    # in its socket buffer and is applied after the pause.)
    docker("network", "disconnect", NETWORK, STANDBY)
    with pg.connect(PRIMARY) as conn:
        conn.execute("INSERT INTO orders VALUES (2, 'acknowledged to the client')")
        assert conn.execute("SELECT count(*) FROM orders").fetchone() == (2,)
    docker("kill", PRIMARY)  # the primary is lost before the standby received the commit
    docker("network", "connect", NETWORK, STANDBY)
    pg.wait_ready(STANDBY)
    promote_standby(pg)
    with pg.connect(STANDBY) as conn:
        assert conn.execute("SELECT id FROM orders ORDER BY id").fetchall() == [(1,)]
        assert timeline(conn) == 2
        conn.execute("INSERT INTO orders VALUES (3, 'written to the new primary')")


def test_without_fencing_the_old_primary_comes_back_writable(pg: PgCluster) -> None:
    promote_standby(pg)  # for example after a network partition hid a healthy primary
    with pg.connect(STANDBY) as new_primary:
        new_primary.execute("INSERT INTO orders VALUES (2, 'on the new primary')")
    docker("restart", PRIMARY)
    pg.wait_ready(PRIMARY)
    with pg.connect(PRIMARY) as old_primary, pg.connect(STANDBY) as new_primary:
        # Two writable nodes with diverged histories: split brain.
        assert old_primary.execute("SELECT pg_is_in_recovery()").fetchone() == (False,)
        assert new_primary.execute("SELECT pg_is_in_recovery()").fetchone() == (False,)
        old_primary.execute("INSERT INTO orders VALUES (2, 'on the old primary')")
        assert old_primary.execute("SELECT note FROM orders WHERE id = 2").fetchone() == (
            "on the old primary",
        )
        assert new_primary.execute("SELECT note FROM orders WHERE id = 2").fetchone() == (
            "on the new primary",
        )
        assert (timeline(old_primary), timeline(new_primary)) == (1, 2)


def test_a_fenced_old_primary_rejoins_only_as_a_standby(pg: PgCluster, tmp_path) -> None:
    docker("stop", PRIMARY)  # fence first: the old primary cannot accept writes while stopped
    promote_standby(pg)
    with pg.connect(STANDBY) as new_primary:
        new_primary.execute("INSERT INTO orders VALUES (2, 'on the new primary')")
    # Before it starts again, mark it as a standby. It cannot follow the new primary until it is
    # rebuilt or rewound (pg_rewind), but it comes back read-only instead of as a second primary.
    signal = tmp_path / "standby.signal"
    signal.touch()
    docker("cp", str(signal), f"{PRIMARY}:/var/lib/postgresql/19/docker/standby.signal")
    docker("start", PRIMARY)
    pg.wait_ready(PRIMARY)
    with pg.connect(PRIMARY) as fenced:
        assert fenced.execute("SELECT pg_is_in_recovery()").fetchone() == (True,)
        with pytest.raises(errors.ReadOnlySqlTransaction):
            fenced.execute("INSERT INTO orders VALUES (3, 'refused')")
