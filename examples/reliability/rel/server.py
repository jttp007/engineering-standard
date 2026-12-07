"""A tiny HTTP server with liveness, readiness, and graceful draining.

``/livez`` answers whether the process can make progress (restart it if not).
``/readyz`` answers whether it should receive traffic: false while starting,
while the instance itself cannot serve (configuration or caches not loaded),
and from the moment draining begins. It does not check shared dependencies
such as the database: if it did, one database blip would take every instance
out of the load balancer at once, turning partial errors into a full outage.
Draining keeps serving in-flight requests, waits for the load balancer to
notice the failed readiness check, then stops accepting and exits once the
in-flight work is done or the grace period runs out.
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

Handler = Callable[[], Awaitable[tuple[int, str]]]


@dataclass(slots=True)
class DrainResult:
    completed: int
    aborted: int


class Server:
    def __init__(self, routes: dict[str, Handler]) -> None:
        self.routes = dict(routes)
        self.started = False
        self.can_serve = True  # the instance's own resources, not shared dependencies
        self.draining = False
        self._server: asyncio.Server | None = None
        self._in_flight: set[asyncio.Task[None]] = set()
        self.completed = 0

    @property
    def ready(self) -> bool:
        return self.started and self.can_serve and not self.draining

    async def start(self, host: str = "127.0.0.1") -> int:
        self._server = await asyncio.start_server(self._accept, host, 0)
        self.started = True
        port: int = self._server.sockets[0].getsockname()[1]
        return port

    async def _accept(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        task = asyncio.current_task()
        if task is None:
            raise RuntimeError("connections are handled inside a task")
        self._in_flight.add(task)
        try:
            request_line = (await reader.readline()).decode("latin-1").split()
            while (await reader.readline()) not in (b"\r\n", b"\n", b""):
                pass
            path = request_line[1] if len(request_line) >= 2 else ""
            status, body = await self._route(path)
            reason = {200: "OK", 404: "Not Found", 503: "Service Unavailable"}.get(status, "")
            writer.write(
                f"HTTP/1.1 {status} {reason}\r\nContent-Length: {len(body)}\r\n"
                f"Connection: close\r\n\r\n{body}".encode()
            )
            await writer.drain()
            self.completed += 1
        finally:
            self._in_flight.discard(task)
            writer.close()
            with contextlib.suppress(ConnectionError):
                await writer.wait_closed()

    async def _route(self, path: str) -> tuple[int, str]:
        if path == "/livez":
            return 200, "ok"
        if path == "/readyz":
            return (200, "ready") if self.ready else (503, "not ready")
        handler = self.routes.get(path)
        if handler is None:
            return 404, "not found"
        return await handler()

    async def drain(self, deregistration_delay: float, grace: float) -> DrainResult:
        """Fail readiness, keep serving for ``deregistration_delay``, stop accepting,
        then wait up to the rest of ``grace`` for in-flight requests."""
        if deregistration_delay >= grace:
            raise ValueError("the grace period must be longer than the deregistration delay")
        if self._server is None:
            raise RuntimeError("start the server before draining it")
        self.draining = True
        before = self.completed
        loop = asyncio.get_running_loop()
        deadline = loop.time() + grace
        await asyncio.sleep(deregistration_delay)
        self._server.close()
        pending = set(self._in_flight)
        aborted = 0
        if pending:
            _, still_running = await asyncio.wait(pending, timeout=deadline - loop.time())
            for task in still_running:
                task.cancel()
            aborted = len(still_running)
            if still_running:
                await asyncio.wait(still_running)
        await self._server.wait_closed()
        return DrainResult(completed=self.completed - before, aborted=aborted)


async def get(port: int, path: str) -> tuple[int, str]:
    """Minimal client: one request per connection."""
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    writer.write(f"GET {path} HTTP/1.1\r\nHost: localhost\r\n\r\n".encode())
    await writer.drain()
    response = await reader.read()
    writer.close()
    with contextlib.suppress(ConnectionError):
        await writer.wait_closed()
    head, _, body = response.decode("latin-1").partition("\r\n\r\n")
    if not head:
        raise ConnectionError("connection closed without a response")
    return int(head.split()[1]), body
