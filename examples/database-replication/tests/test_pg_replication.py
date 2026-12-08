"""Streaming replication: transport security, read-only standbys, lag, and synchronous commit."""

from __future__ import annotations

import threading
import time

import psycopg
import pytest
from psycopg import errors

from replab.docker import docker
from replab.pg import PRIMARY, STANDBY, PgCluster, wait_for_replay


@pytest.fixture(scope="module")
def pg(docker_ready: None) -> PgCluster:
    cluster = PgCluster().up()
    yield cluster
    cluster.down()


@pytest.fixture
def table(pg: PgCluster) -> str:
    with pg.connect(PRIMARY) as conn:
        conn.execute("DROP TABLE IF EXISTS notes")
        conn.execute("CREATE TABLE notes (id bigint PRIMARY KEY, body text NOT NULL)")
        lsn = conn.execute("SELECT pg_current_wal_lsn()").fetchone()[0]
    with pg.connect(STANDBY) as standby:
        wait_for_replay(standby, str(lsn))
    return "notes"


def test_the_standby_streams_over_tls(pg: PgCluster) -> None:
    with pg.connect(PRIMARY) as conn:
        rows = conn.execute(
            "SELECT r.application_name, r.state, s.ssl, s.version FROM pg_stat_replication r "
            "JOIN pg_stat_ssl s USING (pid)"
        ).fetchall()
    assert rows == [("pg2", "streaming", True, "TLSv1.3")]
    with pg.connect(STANDBY) as conn:
        conninfo = conn.execute("SELECT conninfo FROM pg_stat_wal_receiver").fetchone()[0]
    assert "sslmode=verify-full" in conninfo
    assert "password=********" in conninfo, "the receiver view masks the password"


def test_replication_without_tls_is_refused(pg: PgCluster) -> None:
    result = pg.psql_in(
        STANDBY, f"host={PRIMARY} user=replicator sslmode=disable replication=true", "IDENTIFY_SYSTEM"
    )
    assert result.returncode != 0
    assert "no pg_hba.conf entry for replication connection" in result.stderr
    assert "no encryption" in result.stderr


def test_a_primary_whose_certificate_does_not_match_is_refused(pg: PgCluster) -> None:
    address = docker(
        "inspect", "-f", "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}", PRIMARY
    ).strip()
    result = pg.psql_in(
        STANDBY,
        f"host={address} user=replicator sslmode=verify-full sslrootcert=/certs/ca.crt replication=true",
        "IDENTIFY_SYSTEM",
    )
    assert result.returncode != 0
    assert "does not match host name" in result.stderr


def test_the_standby_refuses_writes(pg: PgCluster, table: str) -> None:
    with pg.connect(STANDBY) as conn:
        assert conn.execute("SELECT pg_is_in_recovery()").fetchone() == (True,)
        with pytest.raises(errors.ReadOnlySqlTransaction):
            conn.execute("INSERT INTO notes VALUES (1, 'written to a standby')")


def test_a_lagging_standby_serves_stale_reads_until_it_replays_the_commit(pg: PgCluster, table: str) -> None:
    with pg.connect(PRIMARY) as primary, pg.connect(STANDBY) as standby:
        standby.execute("SELECT pg_wal_replay_pause()")
        try:
            primary.execute("INSERT INTO notes VALUES (1, 'saved')")
            commit_lsn = str(primary.execute("SELECT pg_current_wal_lsn()").fetchone()[0])
            time.sleep(0.5)  # the WAL has been received; replay is what is paused
            assert standby.execute("SELECT count(*) FROM notes").fetchone() == (0,)
            lag_bytes = primary.execute(
                "SELECT pg_wal_lsn_diff(pg_current_wal_lsn(), replay_lsn) FROM pg_stat_replication"
            ).fetchone()[0]
            assert lag_bytes > 0
            with pytest.raises(TimeoutError):
                wait_for_replay(standby, commit_lsn, timeout=1)
        finally:
            standby.execute("SELECT pg_wal_replay_resume()")
        wait_for_replay(standby, commit_lsn)
        assert standby.execute("SELECT body FROM notes WHERE id = 1").fetchone() == ("saved",)


def test_a_replica_copies_a_mistaken_delete(pg: PgCluster, table: str) -> None:
    with pg.connect(PRIMARY) as primary, pg.connect(STANDBY) as standby:
        primary.execute("INSERT INTO notes SELECT g, 'row ' || g FROM generate_series(1, 100) g")
        primary.execute("DELETE FROM notes")  # the forgotten WHERE clause
        wait_for_replay(standby, str(primary.execute("SELECT pg_current_wal_lsn()").fetchone()[0]))
        assert standby.execute("SELECT count(*) FROM notes").fetchone() == (0,)


@pytest.fixture
def synchronous(pg: PgCluster) -> None:
    with pg.connect(PRIMARY) as conn:
        conn.execute("ALTER SYSTEM SET synchronous_standby_names = 'pg2'")
        conn.execute("SELECT pg_reload_conf()")
        time.sleep(0.5)
        assert conn.execute("SELECT sync_state FROM pg_stat_replication").fetchone() == ("sync",)
    yield
    docker("unpause", STANDBY, check=False)
    with pg.connect(PRIMARY) as conn:
        conn.execute("ALTER SYSTEM RESET synchronous_standby_names")
        conn.execute("SELECT pg_reload_conf()")


def test_a_synchronous_commit_waits_for_the_standby(pg: PgCluster, table: str, synchronous: None) -> None:
    docker("pause", STANDBY)
    notices: list[str] = []
    with pg.connect(PRIMARY) as conn:
        conn.add_notice_handler(lambda diag: notices.append(diag.message_primary or ""))
        # statement_timeout does not cover the commit wait, so the client cancels it instead.
        cancel = threading.Timer(1.5, conn.cancel_safe)
        started = time.monotonic()
        cancel.start()
        conn.execute("INSERT INTO notes VALUES (1, 'waits for the standby')")
        waited = time.monotonic() - started
        # Cancelling the wait does not undo the commit: it is durable locally, maybe not on the standby.
        assert waited >= 1.4
        assert any("canceling wait for synchronous replication" in notice for notice in notices)
        assert conn.execute("SELECT count(*) FROM notes").fetchone() == (1,)

        # synchronous_commit = local opts one transaction out of the wait.
        conn.execute("SET synchronous_commit = local")
        started = time.monotonic()
        conn.execute("INSERT INTO notes VALUES (2, 'does not wait')")
        assert time.monotonic() - started < 1


def test_synchronous_commit_returns_once_the_standby_confirms(
    pg: PgCluster, table: str, synchronous: None
) -> None:
    with pg.connect(PRIMARY) as conn, pg.connect(STANDBY) as standby:
        conn.execute("SET synchronous_commit = remote_apply")
        conn.execute("INSERT INTO notes VALUES (1, 'applied on the standby before commit returns')")
        assert standby.execute("SELECT count(*) FROM notes").fetchone() == (1,)


def test_connections_to_the_standby_can_require_a_writable_primary(pg: PgCluster) -> None:
    with pytest.raises(psycopg.OperationalError, match="read-only|not a primary|session is read-only"):
        pg.connect(STANDBY, target_session_attrs="read-write").close()
