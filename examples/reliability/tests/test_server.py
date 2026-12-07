import asyncio

import pytest

from rel.server import Server, get


async def slow() -> tuple[int, str]:
    await asyncio.sleep(0.3)
    return 200, "slow done"


async def hangs() -> tuple[int, str]:
    await asyncio.sleep(30)
    return 200, "never"


async def fast() -> tuple[int, str]:
    return 200, "fast"


def make_server() -> Server:
    return Server({"/slow": slow, "/hang": hangs, "/fast": fast})


def test_not_ready_before_start_and_ready_after() -> None:
    async def scenario() -> None:
        server = make_server()
        assert not server.ready
        port = await server.start()
        assert await get(port, "/readyz") == (200, "ready")
        assert await get(port, "/livez") == (200, "ok")
        assert await get(port, "/fast") == (200, "fast")
        assert await get(port, "/missing") == (404, "not found")
        await server.drain(deregistration_delay=0.0, grace=1.0)

    asyncio.run(scenario())


def test_an_instance_that_cannot_serve_fails_readiness_but_not_liveness() -> None:
    async def scenario() -> None:
        server = make_server()
        port = await server.start()
        server.can_serve = False  # for example, its cache is being reloaded
        assert await get(port, "/readyz") == (503, "not ready")
        assert await get(port, "/livez") == (200, "ok")  # a restart would not help
        server.can_serve = True
        assert await get(port, "/readyz") == (200, "ready")
        await server.drain(deregistration_delay=0.0, grace=1.0)

    asyncio.run(scenario())


def test_draining_fails_readiness_but_keeps_serving_until_deregistered() -> None:
    async def scenario() -> None:
        server = make_server()
        port = await server.start()
        drain = asyncio.create_task(server.drain(deregistration_delay=0.3, grace=2.0))
        await asyncio.sleep(0.05)
        assert await get(port, "/readyz") == (503, "not ready")
        assert await get(port, "/livez") == (200, "ok")
        assert await get(port, "/fast") == (200, "fast")  # stragglers still get answers
        result = await drain
        assert result.completed == 3
        assert result.aborted == 0
        with pytest.raises(ConnectionError):
            await get(port, "/fast")  # after the delay, the listener is gone

    asyncio.run(scenario())


def test_in_flight_requests_finish_during_the_drain() -> None:
    async def scenario() -> None:
        server = make_server()
        port = await server.start()
        requests = [asyncio.create_task(get(port, "/slow")) for _ in range(3)]
        await asyncio.sleep(0.05)
        result = await server.drain(deregistration_delay=0.05, grace=2.0)
        assert await asyncio.gather(*requests) == [(200, "slow done")] * 3
        assert (result.completed, result.aborted) == (3, 0)

    asyncio.run(scenario())


def test_requests_still_running_at_the_end_of_the_grace_period_are_aborted() -> None:
    async def scenario() -> None:
        server = make_server()
        port = await server.start()
        stuck = asyncio.create_task(get(port, "/hang"))
        finishing = asyncio.create_task(get(port, "/slow"))
        await asyncio.sleep(0.05)
        loop = asyncio.get_running_loop()
        started = loop.time()
        result = await server.drain(deregistration_delay=0.05, grace=0.6)
        assert loop.time() - started < 1.5  # bounded by the grace period, not by the request
        assert (result.completed, result.aborted) == (1, 1)
        assert await finishing == (200, "slow done")
        with pytest.raises(ConnectionError):
            await stuck  # the client sees the connection close and can retry elsewhere

    asyncio.run(scenario())


def test_grace_period_must_outlast_the_deregistration_delay() -> None:
    async def scenario() -> None:
        server = make_server()
        await server.start()
        with pytest.raises(ValueError, match="grace period"):
            await server.drain(deregistration_delay=5.0, grace=5.0)
        await server.drain(deregistration_delay=0.0, grace=1.0)

    asyncio.run(scenario())


def test_draining_a_server_that_never_started_is_an_error() -> None:
    with pytest.raises(RuntimeError, match="start the server"):
        asyncio.run(make_server().drain(deregistration_delay=0.0, grace=1.0))
