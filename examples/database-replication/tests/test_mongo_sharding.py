"""MongoDB sharding: query routing by shard key, hot shards from monotonic keys, and uniqueness."""

from __future__ import annotations

import pytest
from pymongo.errors import OperationFailure

from replab.mongo import ShardedCluster


@pytest.fixture(scope="module")
def cluster(docker_ready: None) -> ShardedCluster:
    sharded = ShardedCluster().up()
    with sharded.client(sharded.router) as client:
        client.admin.command("balancerStop")  # chunks move only when a test moves them
        client.admin.command("enableSharding", "shop", primaryShard=sharded.shards[0].name)
        client.admin.command("shardCollection", "shop.orders", key={"tenant_id": "hashed"})
        client.shop.orders.insert_many(
            [{"tenant_id": i % 50, "status": "open" if i % 3 else "paid", "n": i} for i in range(3000)]
        )
    yield sharded
    sharded.down()


def stage(explain: dict) -> str:
    return explain["queryPlanner"]["winningPlan"]["stage"]


def shards_in(explain: dict) -> int:
    return len(explain["queryPlanner"]["winningPlan"]["shards"])


def test_a_hashed_key_spreads_documents_over_both_shards(cluster: ShardedCluster) -> None:
    counts = [cluster.count_on(shard, "shop", "orders") for shard in cluster.shards]
    assert sum(counts) == 3000
    assert min(counts) > 3000 * 0.3, counts


def test_a_query_on_the_shard_key_goes_to_one_shard(cluster: ShardedCluster) -> None:
    with cluster.client(cluster.router) as client:
        explain = client.shop.orders.find({"tenant_id": 7}).explain()
    assert stage(explain) == "SINGLE_SHARD"
    assert shards_in(explain) == 1


def test_a_query_without_the_shard_key_asks_every_shard(cluster: ShardedCluster) -> None:
    with cluster.client(cluster.router) as client:
        explain = client.shop.orders.find({"status": "paid"}).explain()
        assert client.shop.orders.count_documents({"status": "paid"}) == 1000
    assert stage(explain) == "SHARD_MERGE"
    assert shards_in(explain) == 2


def test_a_monotonic_range_key_sends_every_new_insert_to_one_shard(cluster: ShardedCluster) -> None:
    first, second = (shard.name for shard in cluster.shards)
    with cluster.client(cluster.router) as client:
        client.admin.command("shardCollection", "shop.events", key={"seq": 1})
        client.shop.events.insert_many([{"seq": i} for i in range(1000)])
        # Two ranges on two shards: [MinKey, 1000) stays, [1000, MaxKey) moves.
        client.admin.command("split", "shop.events", middle={"seq": 1000})
        client.admin.command("moveRange", "shop.events", min={"seq": 1000}, toShard=second)
        before = [cluster.count_on(shard, "shop", "events") for shard in cluster.shards]
        client.shop.events.insert_many([{"seq": i} for i in range(1000, 3000)])  # new, ever-larger keys
    after = [cluster.count_on(shard, "shop", "events") for shard in cluster.shards]
    assert before == [1000, 0], f"{first} holds the old range"
    assert after == [1000, 2000], "every new insert went to the shard that owns the top range"


def test_a_unique_index_must_start_with_the_shard_key(cluster: ShardedCluster) -> None:
    with cluster.client(cluster.router) as client:
        client.admin.command("shardCollection", "shop.accounts", key={"tenant_id": 1})
        accounts = client.shop.accounts
        with pytest.raises(
            OperationFailure, match="cannot create index with .unique. .* with shard key pattern"
        ):
            accounts.create_index("email", unique=True)
        # Unique per tenant is enforceable; globally unique e-mail needs another design.
        accounts.create_index([("tenant_id", 1), ("email", 1)], unique=True)
        accounts.insert_one({"tenant_id": 1, "email": "a@example.test"})
        accounts.insert_one({"tenant_id": 2, "email": "a@example.test"})
        with pytest.raises(OperationFailure, match="duplicate key"):
            accounts.insert_one({"tenant_id": 1, "email": "a@example.test"})
