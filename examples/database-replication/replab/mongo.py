"""Throwaway MongoDB replica sets and a small sharded cluster with internal (keyfile) authentication.

Members run on a private Docker network under their container names, and each publishes the
same port on 127.0.0.1. Tests connect to one member at a time (directConnection) because the host
cannot resolve the members' names; mongos is the only entry point to the sharded cluster.
"""

from __future__ import annotations

import secrets
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from pymongo import MongoClient, WriteConcern

from replab.docker import docker, eventually, remove

NETWORK = "es-rep-mongo-net"

_MONGOD = (
    "set -e; install -o mongodb -m 400 /keys/keyfile /tmp/keyfile; "
    'exec gosu mongodb mongod --bind_ip_all --keyFile /tmp/keyfile --wiredTigerCacheSizeGB 0.25 "$@"'
)
_MONGOS = (
    "set -e; install -o mongodb -m 400 /keys/keyfile /tmp/keyfile; "
    'exec gosu mongodb mongos --bind_ip_all --keyFile /tmp/keyfile "$@"'
)


@dataclass
class Member:
    name: str
    port: int

    @property
    def host(self) -> str:
        return f"{self.name}:{self.port}"


@dataclass
class MongoBase:
    image: str = "mongo:9.0"
    password: str = field(default_factory=lambda: secrets.token_hex(16))
    _keys: tempfile.TemporaryDirectory | None = None

    def _prepare(self) -> Path:
        self._keys = tempfile.TemporaryDirectory(prefix="es-rep-keys-")
        keys = Path(self._keys.name)
        keys.chmod(0o755)
        (keys / "keyfile").write_text(
            secrets.token_urlsafe(96).replace("-", "+").replace("_", "/"), encoding="utf-8"
        )
        (keys / "keyfile").chmod(0o644)  # copied with mode 400 for the mongodb user inside each container
        docker("network", "create", NETWORK, check=False)
        return keys

    def _start(self, member: Member, script: str, *args: str) -> None:
        docker(
            "run",
            "-d",
            "--name",
            member.name,
            "--hostname",
            member.name,
            "--network",
            NETWORK,
            "-p",
            f"127.0.0.1:{member.port}:{member.port}",
            "-v",
            f"{self._keys.name}:/keys:ro",
            "--entrypoint",
            "bash",
            self.image,
            "-c",
            script,
            "mongod",
            "--port",
            str(member.port),
            *args,
        )

    def _shell(self, member: Member, javascript: str) -> str:
        """Run mongosh inside the member's container, where the localhost exception allows the first user."""
        return docker(
            "exec",
            "-e",
            "ES_PW",
            member.name,
            "mongosh",
            "--quiet",
            "--port",
            str(member.port),
            "--eval",
            javascript,
            secret_env={"ES_PW": self.password},
        )

    def _create_root(self, member: Member) -> None:
        self._shell(
            member,
            "db.getSiblingDB('admin').createUser({user: 'root', pwd: process.env.ES_PW, roles: ['root']})",
        )

    def client(self, member: Member, **options: object) -> MongoClient:
        settings = {"serverSelectionTimeoutMS": 5000, **options}
        return MongoClient(
            "127.0.0.1",
            member.port,
            directConnection=True,
            username="root",
            password=self.password,
            **settings,
        )

    def _wait_up(self, member: Member) -> None:
        eventually(
            lambda: "1" in self._shell(member, "db.runCommand({ping: 1}).ok"),
            timeout=90,
            what=f"{member.name} up",
        )

    def _cleanup(self, names: list[str]) -> None:
        remove(*names)
        if self._keys is not None:
            self._keys.cleanup()
            self._keys = None


@dataclass
class ReplicaSet(MongoBase):
    name: str = "rs0"
    members: list[Member] = field(
        default_factory=lambda: [Member(f"es-rep-mongo{i}", 57100 + i) for i in (1, 2, 3)]
    )

    def up(self, *, test_commands: bool = False) -> ReplicaSet:
        self.down()
        self._prepare()
        extra = ["--setParameter", "enableTestCommands=1"] if test_commands else []
        for member in self.members:
            self._start(member, _MONGOD, "--replSet", self.name, *extra)
        for member in self.members:
            self._wait_up(member)
        config = {
            "_id": self.name,
            # The first member is preferred as primary so each test starts from the same layout.
            "members": [
                {"_id": i, "host": m.host, "priority": 2 if i == 0 else 1} for i, m in enumerate(self.members)
            ],
        }
        self._shell(self.members[0], f"rs.initiate({config!r})".replace("'", '"'))
        eventually(
            lambda: "true" in self._shell(self.members[0], "db.hello().isWritablePrimary"),
            timeout=60,
            what="first primary",
        )
        self._create_root(self.members[0])
        eventually(lambda: self.healthy(), timeout=60, what="all members healthy")
        # Members validate signed cluster times with keys the primary generates after its election.
        # Wait until every member has them, or a client can get KeyNotFound from a lagging member.
        with self.client(self.members[0]) as client:
            # A signed reply shows the keys exist; a write acknowledged by all members shows each has them.
            eventually(
                lambda: "signature" in client.admin.command("ping").get("$clusterTime", {}),
                timeout=60,
                what="signing keys",
            )
            client.es_rep.get_collection(
                "ready", write_concern=WriteConcern(w=len(self.members), wtimeout=30000)
            ).insert_one({})
        return self

    def down(self) -> None:
        self._cleanup([m.name for m in self.members])
        docker("network", "rm", NETWORK, check=False)

    def state(self, member: Member) -> str:
        with self.client(member, serverSelectionTimeoutMS=2000) as client:
            hello = client.admin.command("hello")
        return (
            "PRIMARY"
            if hello.get("isWritablePrimary")
            else "SECONDARY"
            if hello.get("secondary")
            else "OTHER"
        )

    def primary(self, among: list[Member] | None = None) -> Member:
        def find() -> Member | None:
            for member in among or self.members:
                try:
                    if self.state(member) == "PRIMARY":
                        return member
                except Exception:  # noqa: BLE001 - an unreachable member is simply not primary
                    continue
            return None

        return eventually(find, timeout=60, what="a primary")

    def healthy(self) -> bool:
        with self.client(self.members[0]) as client:
            status = client.admin.command("replSetGetStatus")
        states = sorted(m["stateStr"] for m in status["members"])
        return states == ["PRIMARY", "SECONDARY", "SECONDARY"]

    def isolate(self, member: Member) -> None:
        docker("network", "disconnect", NETWORK, member.name)

    def reconnect(self, member: Member) -> None:
        docker("network", "connect", "--alias", member.name, NETWORK, member.name)


@dataclass
class ShardedCluster(MongoBase):
    config: Member = field(default_factory=lambda: Member("es-rep-cfg", 57201))
    shards: list[Member] = field(
        default_factory=lambda: [Member("es-rep-shard-a", 57301), Member("es-rep-shard-b", 57302)]
    )
    router: Member = field(default_factory=lambda: Member("es-rep-mongos", 57400))

    def up(self) -> ShardedCluster:
        self.down()
        self._prepare()
        self._start(self.config, _MONGOD, "--configsvr", "--replSet", "cfg")
        for shard in self.shards:
            self._start(shard, _MONGOD, "--shardsvr", "--replSet", shard.name)
        for member in [self.config, *self.shards]:
            self._wait_up(member)
            options = ", configsvr: true" if member is self.config else ""
            replset = "cfg" if member is self.config else member.name
            self._shell(
                member,
                f'rs.initiate({{_id: "{replset}"{options}, members: [{{_id: 0, host: "{member.host}"}}]}})',
            )
            eventually(
                lambda m=member: "true" in self._shell(m, "db.hello().isWritablePrimary"),
                timeout=60,
                what=f"{member.name} primary",
            )
            if member is not self.config:
                self._create_root(member)  # shard-local user, for reading a shard directly in tests
        docker(
            "run",
            "-d",
            "--name",
            self.router.name,
            "--hostname",
            self.router.name,
            "--network",
            NETWORK,
            "-p",
            f"127.0.0.1:{self.router.port}:{self.router.port}",
            "-v",
            f"{self._keys.name}:/keys:ro",
            "--entrypoint",
            "bash",
            self.image,
            "-c",
            _MONGOS,
            "mongos",
            "--port",
            str(self.router.port),
            "--configdb",
            f"cfg/{self.config.host}",
        )
        self._wait_up(self.router)
        self._create_root(self.router)
        with self.client(self.router) as client:
            for shard in self.shards:
                client.admin.command("addShard", f"{shard.name}/{shard.host}", name=shard.name)
        return self

    def down(self) -> None:
        self._cleanup([self.router.name, *[s.name for s in self.shards], self.config.name])
        docker("network", "rm", NETWORK, check=False)

    def count_on(self, shard: Member, database: str, collection: str) -> int:
        """Documents stored on one shard, read on the shard itself rather than through mongos."""
        with self.client(shard) as client:
            return client[database][collection].count_documents({})
