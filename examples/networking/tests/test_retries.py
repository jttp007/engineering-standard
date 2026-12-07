"""Which failures to retry, how long to wait, and how retries multiply load."""

from __future__ import annotations

import random
import socket
from collections.abc import Callable

import pytest

from netlab.retry import Backoff, RetryBudget, call_with_retries
from netlab.servers import Reply, blackhole, scripted
from netlab.timeouts import Deadline, Response, request

IDEMPOTENCY_KEY = "8e0f6c3a-3c55-4f0c-9b1e-2f1d7a0c5b11"


class Sleeps(list[float]):
    """Records requested waits instead of sleeping, so the tests run fast."""

    def __call__(self, seconds: float) -> None:
        self.append(seconds)


def sender(
    port: int, method: str, headers: dict[str, str], deadline: Deadline, read_timeout: float = 2.0
) -> Callable[[], Response]:
    body = b"{}" if method in {"POST", "PUT"} else None
    return lambda: request(
        method, "127.0.0.1", port, deadline=deadline, headers=headers, body=body,
        read_timeout=read_timeout,
    )  # fmt: skip


def run(
    port: int,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    *,
    sleeps: Sleeps,
    deadline_seconds: float = 30,
) -> Response:
    headers = headers or {}
    deadline = Deadline.after(deadline_seconds)
    return call_with_retries(
        sender(port, method, headers, deadline),
        method=method, headers=headers, deadline=deadline,
        sleep=sleeps, rng=random.Random(7),
    )  # fmt: skip


def test_transient_unavailability_is_retried_with_growing_jittered_waits() -> None:
    sleeps = Sleeps()
    with scripted(Reply(503), Reply(503), Reply(200)) as server:
        assert run(server.port, sleeps=sleeps).status == 200
    assert server.requests == 3
    assert len(sleeps) == 2
    assert 0 <= sleeps[0] <= 0.1
    assert 0 <= sleeps[1] <= 0.2


def test_attempts_are_bounded() -> None:
    sleeps = Sleeps()
    with scripted(Reply(503)) as server:
        assert run(server.port, sleeps=sleeps).status == 503
    assert server.requests == 3


def test_retry_after_is_honoured() -> None:
    sleeps = Sleeps()
    with scripted(Reply(429, {"Retry-After": "2"}), Reply(200)) as server:
        assert run(server.port, sleeps=sleeps).status == 200
    assert sleeps[0] >= 2.0


def test_a_wait_longer_than_the_deadline_is_not_attempted() -> None:
    sleeps = Sleeps()
    with scripted(Reply(503, {"Retry-After": "30"}), Reply(200)) as server:
        assert run(server.port, sleeps=sleeps, deadline_seconds=5).status == 503
    assert server.requests == 1
    assert sleeps == []


@pytest.mark.parametrize("status", [400, 401, 404, 409, 422, 500])
def test_errors_that_a_retry_cannot_fix_are_returned_at_once(status: int) -> None:
    sleeps = Sleeps()
    with scripted(Reply(status), Reply(200)) as server:
        assert run(server.port, sleeps=sleeps).status == status
    assert server.requests == 1


def test_a_post_without_an_idempotency_key_is_not_repeated() -> None:
    sleeps = Sleeps()
    with scripted(Reply(503), Reply(200)) as server:
        assert run(server.port, "POST", sleeps=sleeps).status == 503
    assert server.requests == 1


def test_a_post_with_an_idempotency_key_is_repeated_with_the_same_key() -> None:
    sleeps = Sleeps()
    headers = {"Idempotency-Key": IDEMPOTENCY_KEY}
    with scripted(Reply(503), Reply(201)) as server:
        assert run(server.port, "POST", headers, sleeps=sleeps).status == 201
    assert server.requests == 2
    assert [seen["Idempotency-Key"] for _, seen in server.seen] == [IDEMPOTENCY_KEY] * 2


def test_a_refused_connection_is_retried_even_for_a_post() -> None:
    # Nothing reached a server, so repeating cannot duplicate an effect.
    with socket.create_server(("127.0.0.1", 0)) as probe:
        closed_port = probe.getsockname()[1]
    sleeps = Sleeps()
    with pytest.raises(ConnectionRefusedError):
        run(closed_port, "POST", sleeps=sleeps)
    assert len(sleeps) == 2  # three attempts


def test_a_timed_out_post_is_not_repeated_but_a_timed_out_get_is() -> None:
    # After a timeout the server may already have acted: only a safe request may be sent again.
    with blackhole() as port:
        for method, expected_attempts in (("POST", 1), ("GET", 3)):
            attempts = 0
            deadline = Deadline.after(30)
            send = sender(port, method, {}, deadline, read_timeout=0.2)

            def counted(send: Callable[[], Response] = send) -> Response:
                nonlocal attempts
                attempts += 1
                return send()

            with pytest.raises(TimeoutError):
                call_with_retries(
                    counted, method=method, headers={}, deadline=deadline,
                    sleep=Sleeps(), rng=random.Random(7),
                )  # fmt: skip
            assert attempts == expected_attempts, method


def test_full_jitter_spreads_clients_out() -> None:
    # 1,000 clients that failed at the same moment. Without jitter they all come back together.
    rng = random.Random(7)
    backoff = Backoff(base=0.1)
    without_jitter = {backoff.base * 2**2 for _ in range(1000)}
    with_jitter = [backoff.delay(2, rng) for _ in range(1000)]
    assert len(without_jitter) == 1
    assert len(set(with_jitter)) == 1000
    assert max(with_jitter) <= 0.4
    buckets = [0] * 4
    for delay in with_jitter:
        buckets[min(3, int(delay / 0.1))] += 1
    assert all(200 <= count <= 300 for count in buckets), buckets


def test_a_retry_budget_caps_extra_load_during_an_outage() -> None:
    def total_attempts(budget_factory: Callable[[], RetryBudget] | None) -> int:
        attempts = 0
        shared = budget_factory() if budget_factory else RetryBudget(ratio=1, reserve=10**9)

        def failing() -> Response:
            nonlocal attempts
            attempts += 1
            return Response(503, {}, b"")

        for _ in range(1000):
            call_with_retries(
                failing, method="GET", headers={}, deadline=Deadline.after(60),
                budget=shared, sleep=Sleeps(), rng=random.Random(7),
            )  # fmt: skip
        return attempts

    assert total_attempts(None) == 3000  # three attempts each: the outage sees triple the load
    assert total_attempts(lambda: RetryBudget(ratio=0.1, reserve=10)) <= 1000 + 100 + 10


def test_retries_at_every_layer_multiply() -> None:
    backend_calls = 0

    def backend() -> Response:
        nonlocal backend_calls
        backend_calls += 1
        return Response(503, {}, b"")

    def layer(inner: Callable[[], Response], attempts: int) -> Callable[[], Response]:
        return lambda: call_with_retries(
            inner, method="GET", headers={}, deadline=Deadline.after(60), max_attempts=attempts,
            budget=RetryBudget(ratio=1, reserve=10**9), sleep=Sleeps(), rng=random.Random(7),
        )  # fmt: skip

    # Edge, service, and data layers each make three attempts: 3 x 3 x 3 calls reach the backend.
    layer(layer(layer(backend, 3), 3), 3)()
    assert backend_calls == 27

    # Retrying at one layer only keeps the amplification at 3.
    backend_calls = 0
    layer(layer(layer(backend, 1), 1), 3)()
    assert backend_calls == 3
