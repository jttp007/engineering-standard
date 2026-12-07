"""An HTTP GET with a connect timeout, a per-read timeout, and an overall deadline."""

from __future__ import annotations

import http.client
import time
from dataclasses import dataclass


class DeadlineExceeded(TimeoutError):
    """The whole operation ran out of time, even if no single read timed out."""


@dataclass(frozen=True)
class Deadline:
    """A point in monotonic time. Pass it down the call chain instead of fresh timeouts."""

    expires_at: float

    @classmethod
    def after(cls, seconds: float) -> Deadline:
        return cls(time.monotonic() + seconds)

    def remaining(self) -> float:
        return max(0.0, self.expires_at - time.monotonic())

    def check(self) -> float:
        """Return the time left, or raise if none is left."""
        left = self.remaining()
        if left <= 0:
            raise DeadlineExceeded("deadline exceeded")
        return left


@dataclass(frozen=True)
class Response:
    status: int
    headers: dict[str, str]
    body: bytes


def request(
    method: str,
    host: str,
    port: int,
    path: str = "/",
    *,
    deadline: Deadline,
    connect_timeout: float = 1.0,
    read_timeout: float = 2.0,
    headers: dict[str, str] | None = None,
    body: bytes | None = None,
) -> Response:
    """Send one request. Each socket operation is bounded by its own timeout and by the deadline.

    A socket timeout bounds one ``connect`` or one ``recv``. A server that sends a byte just
    before every timeout never trips it, so the deadline is checked between reads as well.
    """
    connection = http.client.HTTPConnection(
        host, port, timeout=min(connect_timeout, deadline.check())
    )
    try:
        connection.connect()
        # Keep a reference: http.client drops connection.sock when the response owns it.
        sock = connection.sock
        if sock is None:
            raise ConnectionError("not connected")
        sock.settimeout(min(read_timeout, deadline.check()))
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        chunks: list[bytes] = []
        while not response.isclosed():
            sock.settimeout(min(read_timeout, deadline.check()))
            chunk = response.read1(65536)
            if not chunk:
                break
            chunks.append(chunk)
        return Response(response.status, dict(response.getheaders()), b"".join(chunks))
    except TimeoutError as error:
        if deadline.remaining() <= 0 and not isinstance(error, DeadlineExceeded):
            raise DeadlineExceeded("deadline exceeded") from error
        raise
    finally:
        connection.close()
