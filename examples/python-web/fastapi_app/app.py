"""A small FastAPI service that applies the FastAPI guide's rules.

Request bodies are bounded, hosts and origins are allowlisted, every route
except an explicit public list requires a user, objects are scoped to the
caller's tenant, request models reject unknown and coerced fields, response
models leave internal fields out, errors are RFC 9457 problem details that
never echo input, slow dependencies have a deadline, an expensive dependency
has a concurrency limit, and process-wide resources open and close in the
lifespan.

This module does not use `from __future__ import annotations`: FastAPI reads
the annotations of the route functions defined inside `create_app` at runtime.
"""

import hashlib
import threading
import time
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from http import HTTPStatus
from typing import Annotated, Literal

import anyio
from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

PROBLEM_JSON = "application/problem+json"


@dataclass(frozen=True, slots=True)
class Settings:
    environment: Literal["production", "test"] = "production"
    allowed_hosts: tuple[str, ...] = ("api.example.com",)
    cors_origins: tuple[str, ...] = ("https://app.example.com",)
    max_body_bytes: int = 64 * 1024
    upstream_timeout_seconds: float = 2.0
    report_concurrency: int = 2


@dataclass(frozen=True, slots=True)
class User:
    id: str
    tenant_id: str
    role: Literal["member", "admin"]


@dataclass(slots=True)
class Project:
    id: int
    tenant_id: str
    name: str
    budget_cents: int
    internal_notes: str  # never leaves the service
    comments: list[str] = field(default_factory=list)


class ProjectIn(BaseModel):
    # Reject unknown fields (mass assignment) and "12" for an integer.
    model_config = ConfigDict(extra="forbid", strict=True)

    name: str = Field(min_length=1, max_length=100)
    budget_cents: int = Field(ge=0, le=1_000_000_000)


class CommentIn(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    text: str = Field(min_length=1, max_length=100_000)


class ProjectOut(BaseModel):
    id: int
    name: str
    budget_cents: int


@dataclass(slots=True)
class Pool:
    """Stands in for a database or HTTP connection pool owned by the process."""

    open: bool = False
    sessions_opened: int = 0
    sessions_closed: int = 0


@dataclass(slots=True)
class Resources:
    pool: Pool = field(default_factory=Pool)
    projects: dict[int, Project] = field(default_factory=dict)
    lock: threading.Lock = field(default_factory=threading.Lock)
    report_in_flight: int = 0
    report_peak: int = 0
    tokens: dict[str, User] = field(default_factory=dict)
    upstream: Callable[[], Awaitable[dict[str, int]]] | None = None

    def add_token(self, token: str, user: User) -> None:
        # Keep only a digest, so a leaked memory dump or log of the map holds no tokens.
        self.tokens[hashlib.sha256(token.encode()).hexdigest()] = user


def problem(status: int, detail: str, **extra: object) -> JSONResponse:
    body: dict[str, object] = {
        "type": "about:blank",
        "title": HTTPStatus(status).phrase,
        "status": status,
        "detail": detail,
        **extra,
    }
    return JSONResponse(body, status_code=status, media_type=PROBLEM_JSON)


PUBLIC_PATHS = frozenset({"/health", "/demo/blocking", "/demo/threaded", "/demo/async"})


def create_app(settings: Settings, resources: Resources | None = None) -> FastAPI:
    res = resources if resources is not None else Resources()

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        res.pool.open = True
        try:
            yield
        finally:
            res.pool.open = False  # runs on shutdown, even after errors

    production = settings.environment == "production"
    app = FastAPI(
        title="Projects",
        lifespan=lifespan,
        max_body_size=settings.max_body_bytes,  # unlimited unless set
        docs_url=None if production else "/docs",
        redoc_url=None,
        openapi_url=None if production else "/openapi.json",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
        allow_credentials=False,
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(settings.allowed_hosts))

    @app.exception_handler(HTTPException)
    async def http_error(_request: Request, exc: HTTPException) -> JSONResponse:
        return problem(exc.status_code, str(exc.detail))

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        # FastAPI's default 422 body repeats each submitted value under "input".
        errors = [
            {"location": [str(part) for part in error["loc"]], "message": error["msg"]}
            for error in exc.errors()
        ]
        return problem(422, "The request has invalid fields.", errors=errors)

    @app.exception_handler(Exception)
    async def unexpected_error(_request: Request, _exc: Exception) -> JSONResponse:
        return problem(500, "An unexpected error occurred.")

    # --- Dependencies --------------------------------------------------------

    def current_user(authorization: Annotated[str | None, Header()] = None) -> User:
        scheme, _, token = (authorization or "").partition(" ")
        user = res.tokens.get(hashlib.sha256(token.encode()).hexdigest())
        if scheme.lower() != "bearer" or not token or user is None:
            raise HTTPException(401, "Authentication is required.")
        return user

    def require_admin(user: Annotated[User, Depends(current_user)]) -> User:
        if user.role != "admin":
            raise HTTPException(403, "This action needs the admin role.")
        return user

    def session() -> Iterator[Pool]:
        if not res.pool.open:
            raise HTTPException(503, "The service is not ready.")
        res.pool.sessions_opened += 1
        try:
            yield res.pool
        finally:
            res.pool.sessions_closed += 1  # runs after the response, also on errors

    async def report_slot() -> AsyncIterator[None]:
        res.report_in_flight += 1
        res.report_peak = max(res.report_peak, res.report_in_flight)
        try:
            yield
        finally:
            res.report_in_flight -= 1

    CurrentUser = Annotated[User, Depends(current_user)]
    Session = Annotated[Pool, Depends(session)]
    # One shared Depends object, so every route using it shares the limit.
    ReportSlot = Annotated[None, Depends(report_slot, max_concurrency=settings.report_concurrency)]

    # --- Routes --------------------------------------------------------------

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok" if res.pool.open else "starting"}

    @app.post("/projects", status_code=201, response_model=ProjectOut, max_body_size=2048)
    def create_project(body: ProjectIn, user: CurrentUser, _db: Session) -> Project:
        with res.lock:  # sync routes run in a thread pool
            project = Project(
                id=len(res.projects) + 1,
                tenant_id=user.tenant_id,  # from the identity, never from the body
                name=body.name,
                budget_cents=body.budget_cents,
                internal_notes=f"created by {user.id}",
            )
            res.projects[project.id] = project
        return project

    @app.get("/projects/{project_id}", response_model=ProjectOut)
    def get_project(project_id: int, user: CurrentUser, _db: Session) -> Project:
        project = res.projects.get(project_id)
        # Same answer for "missing" and "another tenant's", so ids cannot be probed.
        if project is None or project.tenant_id != user.tenant_id:
            raise HTTPException(404, "Project not found.")
        return project

    @app.post("/projects/{project_id}/comments", status_code=201)
    def add_comment(
        project_id: int, body: CommentIn, user: CurrentUser, _db: Session
    ) -> dict[str, int]:
        # No route limit here, so the app-wide max_body_size applies.
        project = res.projects.get(project_id)
        if project is None or project.tenant_id != user.tenant_id:
            raise HTTPException(404, "Project not found.")
        with res.lock:
            project.comments.append(body.text)
        return {"comments": len(project.comments)}

    @app.get("/reports/upstream")
    async def upstream_report(_user: CurrentUser) -> dict[str, int]:
        if res.upstream is None:
            raise HTTPException(503, "The report service is not configured.")
        try:
            with anyio.fail_after(settings.upstream_timeout_seconds):
                return await res.upstream()
        except TimeoutError:
            raise HTTPException(504, "The report service did not answer in time.") from None

    @app.get("/reports/expensive")
    async def expensive_report(_user: CurrentUser, _slot: ReportSlot) -> dict[str, int]:
        await anyio.sleep(0.05)
        return {"rows": 10}

    admin = APIRouter(prefix="/admin", dependencies=[Depends(require_admin)])

    @admin.get("/tenants")
    def list_tenants() -> list[str]:
        return sorted({user.tenant_id for user in res.tokens.values()})

    app.include_router(admin)

    demo = APIRouter(prefix="/demo")

    @demo.get("/blocking")
    async def blocking() -> dict[str, str]:
        time.sleep(0.3)  # noqa: ASYNC251 - the anti-pattern: blocks every request on the loop
        return {"done": "blocking"}

    @demo.get("/threaded")
    def threaded() -> dict[str, str]:
        time.sleep(0.3)  # a sync route runs in the thread pool, so the loop stays free
        return {"done": "threaded"}

    @demo.get("/async")
    async def non_blocking() -> dict[str, str]:
        await anyio.sleep(0.3)
        return {"done": "async"}

    app.include_router(demo)
    return app
