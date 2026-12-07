from __future__ import annotations

import re
import time
from collections.abc import Iterator

import anyio
import httpx2 as httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from fastapi_app.app import PUBLIC_PATHS, Resources, Settings, User, create_app

ALICE = {"Authorization": "Bearer alice-token"}  # tenant t1, member
BOB = {"Authorization": "Bearer bob-token"}  # tenant t2, member
ROOT = {"Authorization": "Bearer root-token"}  # tenant t1, admin

TEST_SETTINGS = Settings(
    environment="test",
    allowed_hosts=("testserver", "api.example.com"),
    upstream_timeout_seconds=0.2,
)


def resources() -> Resources:
    res = Resources()
    res.add_token("alice-token", User("alice", "t1", "member"))
    res.add_token("bob-token", User("bob", "t2", "member"))
    res.add_token("root-token", User("root", "t1", "admin"))
    return res


@pytest.fixture
def res() -> Resources:
    return resources()


@pytest.fixture
def client(res: Resources) -> Iterator[TestClient]:
    with TestClient(create_app(TEST_SETTINGS, res)) as test_client:  # runs the lifespan
        yield test_client


def new_project(client: TestClient, headers: dict[str, str] = ALICE) -> int:
    response = client.post(
        "/projects", json={"name": "Roof", "budget_cents": 125000}, headers=headers
    )
    assert response.status_code == 201
    project_id: int = response.json()["id"]
    return project_id


# --- Lifespan and resources -----------------------------------------------------


def test_lifespan_opens_and_closes_process_resources(res: Resources) -> None:
    app = create_app(TEST_SETTINGS, res)
    assert res.pool.open is False
    with TestClient(app) as client:
        assert res.pool.open is True
        assert client.get("/health").json() == {"status": "ok"}
    assert res.pool.open is False


def test_yield_dependency_cleans_up_after_success_and_errors(
    client: TestClient, res: Resources
) -> None:
    project_id = new_project(client)
    assert client.get(f"/projects/{project_id}", headers=BOB).status_code == 404
    assert client.get("/projects/999", headers=ALICE).status_code == 404
    assert res.pool.sessions_opened == res.pool.sessions_closed == 3


def test_requests_before_startup_get_503(res: Resources) -> None:
    client = TestClient(create_app(TEST_SETTINGS, res))  # no `with`: no lifespan
    response = client.post("/projects", json={"name": "x", "budget_cents": 1}, headers=ALICE)
    assert response.status_code == 503


# --- Authentication and authorization ------------------------------------------


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer nope"},
        {"Authorization": "Basic alice-token"},
        {"Authorization": "Bearer "},
    ],
)
def test_missing_or_bad_credentials_get_401(client: TestClient, headers: dict[str, str]) -> None:
    response = client.get("/projects/1", headers=headers)
    assert response.status_code == 401
    assert response.headers["content-type"] == "application/problem+json"


def test_objects_are_scoped_to_the_callers_tenant(client: TestClient) -> None:
    project_id = new_project(client, ALICE)
    assert client.get(f"/projects/{project_id}", headers=ROOT).status_code == 200  # same tenant
    other = client.get(f"/projects/{project_id}", headers=BOB)
    missing = client.get("/projects/424242", headers=BOB)
    # Another tenant's project and a missing one look the same.
    assert (other.status_code, other.json()) == (missing.status_code, missing.json())


def test_admin_router_requires_the_admin_role(client: TestClient) -> None:
    assert client.get("/admin/tenants", headers=ALICE).status_code == 403
    assert client.get("/admin/tenants").status_code == 401
    assert client.get("/admin/tenants", headers=ROOT).json() == ["t1", "t2"]


def test_every_operation_outside_the_public_list_requires_a_user(client: TestClient) -> None:
    # Deny by default, checked from the outside: a new route without authentication fails.
    paths = client.get("/openapi.json").json()["paths"]
    assert set(PUBLIC_PATHS) < set(paths)
    for path, operations in paths.items():
        if path in PUBLIC_PATHS:
            continue
        for method in operations:
            response = client.request(method.upper(), re.sub(r"\{[^}]+\}", "1", path))
            assert response.status_code == 401, (method, path)


# --- Input and output -------------------------------------------------------------


def test_tenant_comes_from_identity_and_internal_fields_stay_inside(
    client: TestClient, res: Resources
) -> None:
    response = client.post(
        "/projects", json={"name": "Roof", "budget_cents": 125000}, headers=ALICE
    )
    assert response.json() == {"id": 1, "name": "Roof", "budget_cents": 125000}
    assert res.projects[1].tenant_id == "t1"
    assert res.projects[1].internal_notes == "created by alice"


@pytest.mark.parametrize(
    "body",
    [
        {"name": "Roof", "budget_cents": 1, "tenant_id": "t2"},  # unknown field
        {"name": "Roof", "budget_cents": "125000"},  # string for an integer
        {"name": "Roof", "budget_cents": 1.0},
        {"name": "Roof", "budget_cents": True},
        {"name": "", "budget_cents": 1},
        {"name": "x" * 101, "budget_cents": 1},
        {"name": "Roof", "budget_cents": -1},
        {"name": "Roof"},
    ],
)
def test_strict_request_model_rejects_bad_bodies(
    client: TestClient, res: Resources, body: dict[str, object]
) -> None:
    response = client.post("/projects", json=body, headers=ALICE)
    assert response.status_code == 422
    assert res.projects == {}


def test_validation_errors_do_not_echo_input(client: TestClient) -> None:
    secret = "card 4111 1111 1111 1111"  # noqa: S105 - a fake value that must not leak
    response = client.post(
        "/projects", json={"name": "Roof", "budget_cents": secret}, headers=ALICE
    )
    assert response.status_code == 422
    assert response.headers["content-type"] == "application/problem+json"
    assert secret not in response.text
    assert response.json()["errors"][0]["location"] == ["body", "budget_cents"]


class EchoBody(BaseModel):  # module level: the annotations here are resolved by name
    amount: int


def test_fastapis_default_validation_error_does_echo_input() -> None:
    # The reason for the custom handler above.
    app = FastAPI()

    @app.post("/")
    def endpoint(body: EchoBody) -> int:
        return body.amount

    response = TestClient(app).post("/", json={"amount": "card 4111 1111 1111 1111"})
    assert response.status_code == 422
    assert "4111 1111 1111 1111" in response.text


def test_unexpected_errors_get_a_generic_problem(res: Resources) -> None:
    async def broken() -> dict[str, int]:
        raise RuntimeError("password=hunter2 at db.internal:5432")

    res.upstream = broken
    with TestClient(create_app(TEST_SETTINGS, res), raise_server_exceptions=False) as client:
        response = client.get("/reports/upstream", headers=ALICE)
    assert response.status_code == 500
    assert response.json() == {
        "type": "about:blank",
        "title": "Internal Server Error",
        "status": 500,
        "detail": "An unexpected error occurred.",
    }
    assert "hunter2" not in response.text


# --- Limits -----------------------------------------------------------------------


def test_app_wide_body_limit_applies_to_routes_without_their_own(client: TestClient) -> None:
    project_id = new_project(client)
    url = f"/projects/{project_id}/comments"
    within = client.post(url, json={"text": "x" * 60_000}, headers=ALICE)
    assert within.status_code == 201  # 60 KB is under the 64 KiB app limit
    over = client.post(url, json={"text": "x" * 70_000}, headers=ALICE)
    assert over.status_code == 413  # the model would allow 100,000 characters


def test_route_limit_is_smaller_than_the_app_limit(client: TestClient, res: Resources) -> None:
    name = "x" * 3000  # within the app's 64 KiB, over the route's 2 KiB
    response = client.post("/projects", json={"name": name, "budget_cents": 1}, headers=ALICE)
    assert response.status_code == 413
    assert res.projects == {}


def test_body_limit_counts_streamed_bytes_without_content_length(client: TestClient) -> None:
    def chunks() -> Iterator[bytes]:
        for _ in range(10):
            yield b'{"name":"' + b"x" * 500

    response = client.post(
        "/projects", content=chunks(), headers={**ALICE, "Content-Type": "application/json"}
    )
    assert response.status_code == 413


def test_upstream_call_has_a_deadline(res: Resources) -> None:
    async def slow() -> dict[str, int]:
        await anyio.sleep(5)
        return {"rows": 1}

    res.upstream = slow
    with TestClient(create_app(TEST_SETTINGS, res)) as client:
        started = time.monotonic()
        response = client.get("/reports/upstream", headers=ALICE)
        elapsed = time.monotonic() - started
    assert response.status_code == 504
    assert elapsed < 2


# --- Hosts, origins, and docs -----------------------------------------------------


def test_unknown_host_is_rejected(client: TestClient) -> None:
    assert client.get("/health", headers={"Host": "evil.example"}).status_code == 400
    assert client.get("/health", headers={"Host": "api.example.com"}).status_code == 200


def test_cors_allows_only_the_listed_origin(client: TestClient) -> None:
    preflight = {"Access-Control-Request-Method": "POST"}
    allowed = client.options(
        "/projects", headers={**preflight, "Origin": "https://app.example.com"}
    )
    assert allowed.headers["access-control-allow-origin"] == "https://app.example.com"
    assert "access-control-allow-credentials" not in allowed.headers
    denied = client.options("/projects", headers={**preflight, "Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in denied.headers


def test_docs_are_off_in_production() -> None:
    production = Settings(allowed_hosts=("testserver",))
    with TestClient(create_app(production, resources())) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/openapi.json").status_code == 404
    with TestClient(create_app(TEST_SETTINGS, resources())) as client:
        assert client.get("/openapi.json").status_code == 200


# --- Concurrency --------------------------------------------------------------------


async def timed_pair(app: FastAPI, path: str) -> float:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        started = time.monotonic()
        async with anyio.create_task_group() as group:
            for _ in range(2):
                group.start_soon(client.get, path)
        return time.monotonic() - started


@pytest.mark.anyio
async def test_blocking_call_in_async_route_serializes_requests() -> None:
    app = create_app(TEST_SETTINGS, resources())
    assert await timed_pair(app, "/demo/blocking") >= 0.55  # 2 x 0.3 s, one after the other


@pytest.mark.anyio
@pytest.mark.parametrize("path", ["/demo/threaded", "/demo/async"])
async def test_thread_pool_and_await_keep_requests_concurrent(path: str) -> None:
    app = create_app(TEST_SETTINGS, resources())
    assert await timed_pair(app, path) < 0.5


@pytest.mark.anyio
async def test_dependency_concurrency_limit(res: Resources) -> None:
    app = create_app(TEST_SETTINGS, res)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        statuses: list[int] = []

        async def call() -> None:
            response = await client.get("/reports/expensive", headers=ALICE)
            statuses.append(response.status_code)

        async with anyio.create_task_group() as group:
            for _ in range(6):
                group.start_soon(call)
    assert statuses == [200] * 6
    assert res.report_peak == TEST_SETTINGS.report_concurrency == 2


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"
