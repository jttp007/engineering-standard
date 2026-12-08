"""A PostgreSQL primary with one streaming standby, replicating over verified TLS.

Topology: two containers on a private Docker network. Each publishes its port on 127.0.0.1
only. The standby is cloned with pg_basebackup and connects as a dedicated replication role
with scram-sha-256 over TLS, verifying the primary's certificate (sslmode=verify-full).
"""

from __future__ import annotations

import secrets
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import psycopg

from replab.docker import docker, eventually, remove

NETWORK = "es-rep-pg-net"
PRIMARY = "es-rep-pg1"
STANDBY = "es-rep-pg2"
PORTS = {PRIMARY: 56001, STANDBY: 56002}

# Copy the key so the server can own it with mode 600, then start with TLS on.
_PRIMARY_START = (
    "set -e; install -o postgres -m 600 /certs/server.key /tmp/server.key; "
    "install -o postgres -m 644 /certs/server.crt /tmp/server.crt; "
    "exec docker-entrypoint.sh postgres -c ssl=on "
    "-c ssl_cert_file=/tmp/server.crt -c ssl_key_file=/tmp/server.key"
)
# Clone the primary, then start as a standby. -R writes primary_conninfo and standby.signal.
_STANDBY_START = (
    'set -e; mkdir -p "$PGDATA"; chown postgres "$PGDATA"; chmod 700 "$PGDATA"; '
    'gosu postgres pg_basebackup -D "$PGDATA" -R -X stream -d "$CLONE_FROM"; '
    "exec docker-entrypoint.sh postgres"
)


def make_certificates(directory: Path, server_name: str) -> None:
    """A throwaway CA and a server certificate whose SAN is the primary's host name."""

    def openssl(*args: str) -> None:
        subprocess.run(["openssl", *args], cwd=directory, check=True, capture_output=True)

    openssl(
        "req",
        "-x509",
        "-newkey",
        "rsa:2048",
        "-nodes",
        "-days",
        "2",
        "-subj",
        "/CN=es-rep test CA",
        "-keyout",
        "ca.key",
        "-out",
        "ca.crt",
    )
    openssl(
        "req",
        "-newkey",
        "rsa:2048",
        "-nodes",
        "-subj",
        f"/CN={server_name}",
        "-keyout",
        "server.key",
        "-out",
        "server.csr",
    )
    (directory / "san.ext").write_text(f"subjectAltName=DNS:{server_name}\n", encoding="utf-8")
    openssl(
        "x509",
        "-req",
        "-in",
        "server.csr",
        "-CA",
        "ca.crt",
        "-CAkey",
        "ca.key",
        "-CAcreateserial",
        "-days",
        "2",
        "-extfile",
        "san.ext",
        "-out",
        "server.crt",
    )
    for name in ("ca.crt", "server.crt", "server.key"):
        (directory / name).chmod(0o644)


@dataclass
class PgCluster:
    image: str = "postgres:19"
    password: str = field(default_factory=lambda: secrets.token_hex(16))
    replication_password: str = field(default_factory=lambda: secrets.token_hex(16))
    _certs: tempfile.TemporaryDirectory | None = None

    def up(self) -> PgCluster:
        self.down()
        self._certs = tempfile.TemporaryDirectory(prefix="es-rep-certs-")
        certs = Path(self._certs.name)
        certs.chmod(0o755)
        make_certificates(certs, PRIMARY)
        docker("network", "create", NETWORK)
        docker(
            "run",
            "-d",
            "--name",
            PRIMARY,
            "--network",
            NETWORK,
            "-p",
            f"127.0.0.1:{PORTS[PRIMARY]}:5432",
            "-v",
            f"{certs}:/certs:ro",
            "-e",
            "POSTGRES_PASSWORD",
            "-e",
            "POSTGRES_INITDB_ARGS=--auth-host=scram-sha-256 --auth-local=peer",
            "--entrypoint",
            "bash",
            self.image,
            "-c",
            _PRIMARY_START,
            secret_env={"POSTGRES_PASSWORD": self.password},
        )
        self.wait_ready(PRIMARY)
        with self.connect(PRIMARY) as conn:
            conn.execute(
                f"CREATE ROLE replicator WITH REPLICATION LOGIN PASSWORD '{self.replication_password}'"
            )
        # Replication only over TLS from the private network; everything else keeps the defaults.
        docker(
            "exec",
            PRIMARY,
            "bash",
            "-c",
            'echo "hostssl replication replicator samenet scram-sha-256" >> "$PGDATA/pg_hba.conf"',
        )
        with self.connect(PRIMARY) as conn:
            conn.execute("SELECT pg_reload_conf()")
        clone_from = (
            f"host={PRIMARY} user=replicator password={self.replication_password} "
            "sslmode=verify-full sslrootcert=/certs/ca.crt application_name=pg2"
        )
        docker(
            "run",
            "-d",
            "--name",
            STANDBY,
            "--network",
            NETWORK,
            "-p",
            f"127.0.0.1:{PORTS[STANDBY]}:5432",
            "-v",
            f"{certs}:/certs:ro",
            "-e",
            "CLONE_FROM",
            "-e",
            "POSTGRES_PASSWORD",
            "--entrypoint",
            "bash",
            self.image,
            "-c",
            _STANDBY_START,
            secret_env={"CLONE_FROM": clone_from, "POSTGRES_PASSWORD": self.password},
        )
        self.wait_ready(STANDBY)
        eventually(lambda: self.streaming_standbys() == ["pg2"], timeout=60, what="standby streaming")
        return self

    def down(self) -> None:
        remove(PRIMARY, STANDBY)
        docker("network", "rm", NETWORK, check=False)
        if self._certs is not None:
            self._certs.cleanup()
            self._certs = None

    def connect(self, node: str, **settings: object) -> psycopg.Connection:
        return psycopg.connect(
            host="127.0.0.1",
            port=PORTS[node],
            user="postgres",
            password=self.password,
            dbname="postgres",
            autocommit=True,
            connect_timeout=5,
            **settings,
        )

    def wait_ready(self, node: str, timeout: float = 90) -> None:
        def ready() -> bool:
            with self.connect(node) as conn:
                return conn.execute("SELECT 1").fetchone() == (1,)

        eventually(ready, timeout=timeout, what=f"{node} accepting connections")

    def streaming_standbys(self) -> list[str]:
        with self.connect(PRIMARY) as conn:
            rows = conn.execute(
                "SELECT application_name FROM pg_stat_replication WHERE state = 'streaming'"
            ).fetchall()
        return [name for (name,) in rows]

    def psql_in(self, node: str, conninfo: str, command: str) -> subprocess.CompletedProcess[str]:
        """Run psql inside a container, as another host on the private network would."""
        return subprocess.run(
            ["docker", "exec", node, "psql", conninfo, "-Atc", command],
            capture_output=True,
            text=True,
            check=False,
        )


def wait_for_replay(standby: psycopg.Connection, lsn: str, timeout: float = 10) -> None:
    """Read-your-writes on a replica: wait until it has replayed the primary's commit position."""
    eventually(
        lambda: standby.execute("SELECT pg_last_wal_replay_lsn() >= %s::pg_lsn", (lsn,)).fetchone()[0],
        timeout=timeout,
        interval=0.05,
        what=f"replay of {lsn}",
    )
