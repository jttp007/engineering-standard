"""Loopback-only FastAPI reference app; not an OAuth provider or production service."""

from __future__ import annotations

import json
import logging
import os
import secrets
import time
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from secure_fastapi_demo.database import connection, initialize_database
from secure_fastapi_demo.security import (
    PASSWORD_HASHER,
    LoginRateLimiter,
    digest_session_token,
    issue_session_token,
    verify_password,
)

LOGGER = logging.getLogger("secure_fastapi_demo.security")
TOKEN_LIFETIME_SECONDS = 900
MAX_REQUEST_PASSWORD_LENGTH = 1024


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class LoginRequest(StrictModel):
    username: Annotated[
        str,
        StringConstraints(min_length=3, max_length=64, pattern=r"^[A-Za-z0-9._-]+$"),
    ]
    password: Annotated[str, Field(min_length=1, max_length=MAX_REQUEST_PASSWORD_LENGTH)]


class CreateRecordRequest(StrictModel):
    title: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=120),
    ]


class SessionResponse(BaseModel):
    token: str
    expires_at: int


class RecordResponse(BaseModel):
    id: int
    title: str
    created_at: int


class Principal(BaseModel):
    user_id: int
    username: str
    tenant_id: int
    role: str


def log_event(event: str, request_id: str, **attributes: str | int | bool) -> None:
    """Emit only explicitly supplied, non-secret fields as a single JSON log record."""
    payload: dict[str, str | int | bool] = {"event": event, "request_id": request_id}
    payload.update(attributes)
    LOGGER.info(json.dumps(payload, separators=(",", ":"), sort_keys=True))


def create_app(
    database_path: str | Path | None = None,
    *,
    login_max_attempts: int = 5,
    token_lifetime_seconds: int = TOKEN_LIFETIME_SECONDS,
) -> FastAPI:
    configured_path = database_path or os.environ.get("ENGINEERING_STANDARD_DB")
    default_path = Path(__file__).resolve().parents[2] / "secure-demo.sqlite3"
    db_path = Path(configured_path).resolve() if configured_path else default_path
    if login_max_attempts < 1 or token_lifetime_seconds < 1:
        raise ValueError("login and token lifetime settings must be positive")
    initialize_database(db_path)
    limiter = LoginRateLimiter(max_attempts=login_max_attempts)
    dummy_password_hash = PASSWORD_HASHER.hash(secrets.token_urlsafe(24))

    app = FastAPI(
        title="Engineering Standard local security reference",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        debug=False,
    )
    app.state.db_path = db_path
    app.state.login_limiter = limiter
    bearer = HTTPBearer(auto_error=False)

    @app.middleware("http")
    async def add_safe_response_envelope(request: Request, call_next):
        request_id = str(uuid4())
        request.state.request_id = request_id
        try:
            response = await call_next(request)
        except Exception:
            log_event("app.unhandled_error", request_id)
            response = JSONResponse(
                status_code=500,
                content={"detail": "Internal server error", "request_id": request_id},
            )
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, _exc: RequestValidationError):
        request_id = request.state.request_id
        log_event("security.request_rejected", request_id, reason="invalid_request")
        return JSONResponse(
            status_code=422,
            content={"detail": "Invalid request", "request_id": request_id},
        )

    def current_principal(
        request: Request,
        credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    ) -> Principal:
        request_id = request.state.request_id
        if credentials is None or credentials.scheme.lower() != "bearer":
            raise HTTPException(
                status_code=401,
                detail="Authentication required",
                headers={"WWW-Authenticate": "Bearer"},
            )
        token = credentials.credentials
        if len(token) > 128 or len(token) < 32:
            raise HTTPException(
                status_code=401,
                detail="Invalid session",
                headers={"WWW-Authenticate": "Bearer"},
            )

        now = int(time.time())
        token_hash = digest_session_token(token)
        with connection(app.state.db_path) as conn:
            row = conn.execute(
                """SELECT u.id, u.username, u.tenant_id, u.role, s.expires_at
                   FROM sessions AS s JOIN users AS u ON u.id = s.user_id
                   WHERE s.token_hash = ? AND u.active = 1""",
                (token_hash,),
            ).fetchone()
            if row is not None and row["expires_at"] <= now:
                conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
                row = None
        if row is None:
            log_event("security.authentication_failed", request_id, reason="invalid_session")
            raise HTTPException(
                status_code=401,
                detail="Invalid session",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return Principal(
            user_id=row["id"],
            username=row["username"],
            tenant_id=row["tenant_id"],
            role=row["role"],
        )

    def require_roles(*allowed_roles: str):
        def enforce(
            request: Request,
            principal: Principal = Depends(current_principal),
        ) -> Principal:
            if principal.role not in allowed_roles:
                log_event(
                    "security.authorization_denied",
                    request.state.request_id,
                    user_id=principal.user_id,
                    action="role_check",
                )
                raise HTTPException(status_code=403, detail="Forbidden")
            return principal

        return enforce

    @app.post("/auth/login", response_model=SessionResponse)
    def login(payload: LoginRequest, request: Request) -> SessionResponse:
        client_key = request.client.host if request.client else "unknown"
        if not limiter.allow(client_key):
            log_event(
                "security.login_throttled",
                request.state.request_id,
                client_class="loopback_demo",
            )
            raise HTTPException(status_code=429, detail="Too many login attempts")

        username = payload.username.lower()
        with connection(app.state.db_path) as conn:
            user = conn.execute(
                "SELECT id, username, tenant_id, password_hash, active "
                "FROM users WHERE username = ?",
                (username,),
            ).fetchone()

        candidate_hash = user["password_hash"] if user is not None else dummy_password_hash
        password_matches = verify_password(candidate_hash, payload.password)
        if user is None or not user["active"] or not password_matches:
            log_event("security.authentication_failed", request.state.request_id, reason="login")
            raise HTTPException(
                status_code=401,
                detail="Invalid username or password",
                headers={"WWW-Authenticate": "Bearer"},
            )

        token = issue_session_token()
        now = int(time.time())
        expires_at = now + token_lifetime_seconds
        with connection(app.state.db_path) as conn:
            conn.execute(
                "INSERT INTO sessions(token_hash, user_id, created_at, expires_at) "
                "VALUES (?, ?, ?, ?)",
                (digest_session_token(token), user["id"], now, expires_at),
            )
        log_event(
            "security.authentication_succeeded",
            request.state.request_id,
            user_id=user["id"],
        )
        return SessionResponse(token=token, expires_at=expires_at)

    @app.post("/auth/logout", status_code=204)
    def logout(
        request: Request,
        credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
        principal: Principal = Depends(current_principal),
    ) -> Response:
        if credentials is None:
            raise HTTPException(status_code=401, detail="Authentication required")
        with connection(app.state.db_path) as conn:
            conn.execute(
                "DELETE FROM sessions WHERE token_hash = ?",
                (digest_session_token(credentials.credentials),),
            )
        log_event("security.session_revoked", request.state.request_id, user_id=principal.user_id)
        return Response(status_code=204)

    @app.get("/auth/me")
    def get_me(
        principal: Principal = Depends(current_principal),
    ) -> Principal:
        return principal

    @app.get("/records", response_model=list[RecordResponse])
    def list_records(
        principal: Principal = Depends(current_principal),
        limit: Annotated[int, Query(ge=1, le=100)] = 50,
    ) -> list[RecordResponse]:
        with connection(app.state.db_path) as conn:
            rows = conn.execute(
                "SELECT id, title, created_at FROM records WHERE tenant_id = ? ORDER BY id LIMIT ?",
                (principal.tenant_id, limit),
            ).fetchall()
        return [RecordResponse(**dict(row)) for row in rows]

    @app.post("/records", response_model=RecordResponse, status_code=201)
    def create_record(
        payload: CreateRecordRequest,
        principal: Principal = Depends(require_roles("editor", "admin")),
    ) -> RecordResponse:
        now = int(time.time())
        with connection(app.state.db_path) as conn:
            cursor = conn.execute(
                "INSERT INTO records(tenant_id, title, created_at) VALUES (?, ?, ?)",
                (principal.tenant_id, payload.title, now),
            )
            record_id = cursor.lastrowid
        return RecordResponse(id=record_id, title=payload.title, created_at=now)

    @app.get("/records/{record_id}", response_model=RecordResponse)
    def get_record(
        record_id: int,
        principal: Principal = Depends(current_principal),
    ) -> RecordResponse:
        with connection(app.state.db_path) as conn:
            row = conn.execute(
                "SELECT id, title, created_at FROM records WHERE id = ? AND tenant_id = ?",
                (record_id, principal.tenant_id),
            ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Record not found")
        return RecordResponse(**dict(row))

    @app.delete("/records/{record_id}", status_code=204)
    def delete_record(
        record_id: int,
        request: Request,
        principal: Principal = Depends(require_roles("admin")),
    ) -> Response:
        with connection(app.state.db_path) as conn:
            cursor = conn.execute(
                "DELETE FROM records WHERE id = ? AND tenant_id = ?",
                (record_id, principal.tenant_id),
            )
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Record not found")
        log_event(
            "security.record_deleted",
            request_id=request.state.request_id,
            user_id=principal.user_id,
        )
        return Response(status_code=204)

    return app


app = create_app()
