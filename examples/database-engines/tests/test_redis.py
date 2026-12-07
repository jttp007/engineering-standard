"""Redis behaviors cited by 05-databases/caching-and-redis.md and 14-technology-standards/databases/redis.md."""

from __future__ import annotations

import random
import time
import uuid

import pytest
import redis

from conftest import require


@pytest.fixture
def r():
    client = redis.Redis(
        host="127.0.0.1",
        port=int(require("ES_REDIS_PORT")),
        password=require("ES_REDIS_PASSWORD"),
        socket_timeout=2,
        socket_connect_timeout=2,
        decode_responses=True,
    )
    client.flushdb()
    client.config_set("maxmemory", "0")
    client.config_set("maxmemory-policy", "noeviction")
    yield client
    client.config_set("maxmemory", "0")
    client.config_set("maxmemory-policy", "noeviction")
    client.flushdb()
    client.close()


class FakeStore:
    """Stands in for the durable source of truth."""

    def __init__(self) -> None:
        self.rows = {"42": "Widget"}
        self.reads = 0

    def load(self, product_id: str) -> str | None:
        self.reads += 1
        return self.rows.get(product_id)


def get_product_name(r: redis.Redis, store: FakeStore, product_id: str, *, tenant: str) -> str | None:
    """Cache-aside: the cache is optional; any miss or cache failure falls back to the store."""
    key = f"v1:tenant:{tenant}:product:{product_id}:name"  # versioned, tenant-scoped key
    try:
        cached = r.get(key)
        if cached is not None:
            return cached
    except redis.RedisError:
        cached = None  # degrade to the source of truth; record a metric in real code
    value = store.load(product_id)
    if value is not None:
        try:
            r.set(key, value, ex=300 + random.randrange(30))  # TTL plus jitter
        except redis.RedisError:
            pass
    return value


def test_cache_aside_hits_after_first_miss_and_survives_cache_outage(r) -> None:
    store = FakeStore()
    assert get_product_name(r, store, "42", tenant="t1") == "Widget"
    assert get_product_name(r, store, "42", tenant="t1") == "Widget"
    assert store.reads == 1
    ttl = r.ttl("v1:tenant:t1:product:42:name")
    assert 300 <= ttl <= 330

    down = redis.Redis(host="127.0.0.1", port=1, socket_connect_timeout=0.2)
    assert get_product_name(down, store, "42", tenant="t1") == "Widget"  # outage degrades, not fails
    assert store.reads == 2


RELEASE_IF_OWNER = """
if redis.call('get', KEYS[1]) == ARGV[1] then
    return redis.call('del', KEYS[1])
end
return 0
"""


def test_lock_release_checks_owner_token(r) -> None:
    release = r.register_script(RELEASE_IF_OWNER)
    token_a = uuid.uuid4().hex
    assert r.set("lock:report:7", token_a, nx=True, px=200)
    time.sleep(0.3)  # holder A stalls past its lease; the lock expires
    token_b = uuid.uuid4().hex
    assert r.set("lock:report:7", token_b, nx=True, px=5000)
    # A naive DEL by A would now delete B's lock. The token check prevents that.
    assert release(keys=["lock:report:7"], args=[token_a]) == 0
    assert r.get("lock:report:7") == token_b
    assert release(keys=["lock:report:7"], args=[token_b]) == 1
    # A lease does not stop a stalled holder from acting after expiry; protected resources
    # still need a fencing token or a conditional write in the durable store.


def test_fixed_window_rate_limit_is_atomic(r) -> None:
    def allow(client_id: str, limit: int = 5, window_s: int = 60) -> bool:
        window = int(time.time() // window_s)
        key = f"rl:{client_id}:{window}"
        pipe = r.pipeline(transaction=True)  # MULTI/EXEC: INCR and EXPIRE apply together
        pipe.incr(key)
        pipe.expire(key, window_s * 2)
        count, _ = pipe.execute()
        return count <= limit

    results = [allow("client-1") for _ in range(7)]
    assert results == [True] * 5 + [False] * 2


def test_eviction_policy_decides_whether_writes_fail_or_keys_disappear(r) -> None:
    payload = "x" * 10_000
    used = int(r.info("memory")["used_memory"])
    r.config_set("maxmemory", str(used + 1_000_000))

    r.config_set("maxmemory-policy", "noeviction")
    with pytest.raises(redis.exceptions.OutOfMemoryError):
        for i in range(1000):
            r.set(f"cache:item:{i}", payload)
    r.flushdb()

    r.config_set("maxmemory-policy", "allkeys-lru")
    for i in range(1000):
        r.set(f"cache:item:{i}", payload)  # never fails; older keys are evicted instead
    assert r.dbsize() < 1000
    assert int(r.info("stats")["evicted_keys"]) > 0


def test_acl_user_restricted_to_key_prefix_and_safe_commands(r) -> None:
    user, password = f"app_{uuid.uuid4().hex[:8]}", uuid.uuid4().hex
    r.acl_setuser(
        user,
        enabled=True,
        passwords=[f"+{password}"],
        keys=["app:*"],
        commands=["+get", "+set", "+del", "+expire", "+ttl"],
    )
    app = redis.Redis(
        host="127.0.0.1",
        port=int(require("ES_REDIS_PORT")),
        username=user,
        password=password,
        decode_responses=True,
    )
    try:
        app.set("app:k", "v")
        with pytest.raises(redis.exceptions.NoPermissionError):
            app.get("admin:k")
        with pytest.raises(redis.exceptions.NoPermissionError):
            app.flushall()
        with pytest.raises(redis.exceptions.NoPermissionError):
            app.config_get("requirepass")
    finally:
        app.close()
        r.acl_deluser(user)
