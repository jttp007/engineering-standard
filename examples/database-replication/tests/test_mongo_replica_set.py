"""MongoDB replica set: which acknowledged writes survive a failover, and reading your own writes.

Each test builds a fresh three-member replica set, because failover changes the topology.
"""

from __future__ import annotations

import time

import pytest
from bson import json_util
from pymongo import ReadPreference, WriteConcern
from pymongo.errors import ExecutionTimeout, WTimeoutError

from replab.docker import docker, eventually
from replab.mongo import ReplicaSet


@pytest.fixture
def rs(docker_ready: None, request: pytest.FixtureRequest) -> ReplicaSet:
    # Only the lagging-secondary test needs test commands, to stop a secondary applying the oplog.
    cluster = ReplicaSet().up(test_commands=request.node.get_closest_marker("test_commands") is not None)
    yield cluster
    cluster.down()


def has(rs: ReplicaSet, member, order_id: int) -> bool:
    with rs.client(member, readPreference="secondaryPreferred") as client:
        return client.shop.orders.find_one({"_id": order_id}) is not None


def test_a_majority_write_survives_the_loss_of_the_primary(rs: ReplicaSet) -> None:
    primary = rs.primary()
    with rs.client(primary) as client:
        orders = client.shop.get_collection(
            "orders", write_concern=WriteConcern(w="majority", wtimeout=10000)
        )
        orders.insert_one({"_id": 1, "total": 100})
    docker("kill", primary.name)
    survivors = [m for m in rs.members if m != primary]
    new_primary = rs.primary(among=survivors)
    assert has(rs, new_primary, 1)


def test_writes_without_a_majority_are_rolled_back_after_failover(rs: ReplicaSet) -> None:
    primary = rs.primary()
    secondaries = [m for m in rs.members if m != primary]
    with rs.client(primary) as client:
        client.shop.orders.insert_one({"_id": 1, "total": 100})  # replicated: w:majority is the default
    for secondary in secondaries:
        rs.isolate(secondary)  # a network partition leaves the primary alone for a few seconds
    with rs.client(primary) as client:
        db = client.shop
        db.get_collection("orders", write_concern=WriteConcern(w=1)).insert_one({"_id": 2, "total": 200})
        with pytest.raises(WTimeoutError):
            db.get_collection("orders", write_concern=WriteConcern(w="majority", wtimeout=2000)).insert_one(
                {"_id": 3, "total": 300}
            )
        # A write concern timeout is not a failure to write: the primary applied the document.
        assert db.orders.count_documents({}) == 3
    docker("kill", primary.name)
    for secondary in secondaries:
        rs.reconnect(secondary)
    new_primary = rs.primary(among=secondaries)
    assert [has(rs, new_primary, order) for order in (1, 2, 3)] == [True, False, False]

    docker("start", primary.name)  # the old primary rejoins and rolls back what the others never had
    eventually(lambda: rs.state(primary) in {"SECONDARY", "PRIMARY"}, timeout=90, what="old primary rejoined")
    eventually(lambda: not has(rs, primary, 2), timeout=60, what="rollback on the old primary")
    # Rolled-back documents are saved to files on the old primary, for someone to reconcile by hand.
    files = docker("exec", primary.name, "find", "/data/db/rollback", "-name", "removed.*.bson").split()
    saved = [f for f in files if "/local.oplog.rs/" not in f]
    assert len(saved) == 1
    dumped = docker("exec", primary.name, "bsondump", "--quiet", saved[0])
    assert sorted(json_util.loads(line)["_id"] for line in dumped.splitlines()) == [2, 3]
    assert [has(rs, primary, order) for order in (1, 2, 3)] == [True, False, False]


@pytest.mark.test_commands
def test_a_causal_session_waits_for_a_lagging_secondary_instead_of_reading_stale_data(rs: ReplicaSet) -> None:
    primary = rs.primary()
    lagging = next(m for m in rs.members if m != primary)
    with rs.client(lagging) as direct:
        entered = direct.admin.command("configureFailPoint", "rsSyncApplyStop", mode="alwaysOn")["count"]
        # Wait until the applier is actually parked at the fail point, not still applying a batch.
        direct.admin.command("waitForFailPoint", "rsSyncApplyStop", timesEntered=entered + 1, maxTimeMS=10000)
    try:
        with rs.client(primary) as writer_client, rs.client(lagging) as reader_client:
            with writer_client.start_session(causal_consistency=True) as session:
                orders = writer_client.shop.orders
                orders.insert_one({"_id": 1, "total": 100}, session=session)
                time.sleep(0.5)
                stale = reader_client.shop.get_collection("orders", read_preference=ReadPreference.SECONDARY)
                assert stale.find_one({"_id": 1}) is None, "a plain secondary read returns stale data"

                with reader_client.start_session(causal_consistency=True) as reader:
                    reader.advance_cluster_time(session.cluster_time)
                    reader.advance_operation_time(session.operation_time)
                    with pytest.raises(ExecutionTimeout):
                        stale.find_one({"_id": 1}, session=reader, max_time_ms=1500)
    finally:
        with rs.client(lagging) as direct:
            direct.admin.command("configureFailPoint", "rsSyncApplyStop", mode="off")
    with rs.client(primary) as writer_client, rs.client(lagging) as reader_client:
        with writer_client.start_session(causal_consistency=True) as session:
            writer_client.shop.orders.find_one({"_id": 1}, session=session)
            with reader_client.start_session(causal_consistency=True) as reader:
                reader.advance_cluster_time(session.cluster_time)
                reader.advance_operation_time(session.operation_time)
                found = reader_client.shop.get_collection(
                    "orders", read_preference=ReadPreference.SECONDARY
                ).find_one({"_id": 1}, session=reader, max_time_ms=10000)
    assert found == {"_id": 1, "total": 100}
