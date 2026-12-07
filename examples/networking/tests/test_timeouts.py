"""What a timeout bounds, what it does not, and why an overall deadline is needed."""

from __future__ import annotations

import socket
import threading
import time
import urllib.request

import pytest

from netlab.servers import blackhole, slow_drip
from netlab.timeouts import Deadline, DeadlineExceeded, request


def test_a_socket_without_a_timeout_waits_for_as_long_as_the_server_does() -> None:
    received: list[bytes] = []
    with blackhole() as port:
        connection = socket.create_connection(("127.0.0.1", port))  # no timeout: blocks forever
        reader = threading.Thread(target=lambda: received.append(connection.recv(1)), daemon=True)
        reader.start()
        reader.join(timeout=1.0)
        assert reader.is_alive(), "recv() should still be waiting after a second"
    # Only the server closing the connection released it.
    reader.join(timeout=5)
    connection.close()
    assert received == [b""]


def test_a_read_timeout_bounds_a_silent_server() -> None:
    with blackhole() as port:
        started = time.monotonic()
        with pytest.raises(TimeoutError) as error:
            request("GET", "127.0.0.1", port, deadline=Deadline.after(10), read_timeout=0.3)
        elapsed = time.monotonic() - started
    assert not isinstance(error.value, DeadlineExceeded)
    assert 0.25 <= elapsed < 1.5


def test_a_per_read_timeout_does_not_bound_a_slow_response() -> None:
    # urllib's timeout applies to each socket operation. One byte every 0.1 s never trips a 0.5 s
    # timeout, so a 2-second trickle takes 2 seconds, and an endless one would never end.
    direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with slow_drip(total_seconds=2.0, interval=0.1) as port:
        started = time.monotonic()
        with direct.open(f"http://127.0.0.1:{port}/", timeout=0.5) as response:
            body = response.read()
        elapsed = time.monotonic() - started
    assert elapsed >= 1.9
    assert len(body) >= 15


def test_an_overall_deadline_bounds_a_slow_response() -> None:
    with slow_drip(total_seconds=10.0, interval=0.1) as port:
        started = time.monotonic()
        with pytest.raises(DeadlineExceeded):
            request("GET", "127.0.0.1", port, deadline=Deadline.after(1.0), read_timeout=0.5)
        elapsed = time.monotonic() - started
    assert 0.9 <= elapsed < 1.6


def test_an_expired_deadline_fails_before_connecting() -> None:
    with blackhole() as port, pytest.raises(DeadlineExceeded):
        request("GET", "127.0.0.1", port, deadline=Deadline(time.monotonic() - 1))
