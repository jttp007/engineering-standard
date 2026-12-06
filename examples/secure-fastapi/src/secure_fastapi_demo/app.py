"""Loopback-only FastAPI reference app; not an OAuth provider or production service."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import time
from contextvars import ContextVar
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError
from starlette.concurrency import run_in_threadpool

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
IDEMPOTENCY_RETENTION_SECONDS = 24 * 60 * 60
WEBHOOK_CLOCK_SKEW_SECONDS = 300
MAX_WEBHOOK_BODY_BYTES = 16_384
IDEMPOTENCY_KEY_PATTERN = re.compile(r"^[A-Za-z0-9._~-]{1,128}$")
WEBHOOK_EVENT_ID_PATTERN = re.compile(r"^[A-Za-z0-9._~-]{1,128}$")
TRACEPARENT_PATTERN = re.compile(r"^00-([0-9a-f]{32})-([0-9a-f]{16})-([0-9a-f]{2})$")
REQUEST_TRACE_CONTEXT: ContextVar[dict[str, str] | None] = ContextVar(
    "request_trace_context", default=None
)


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


class CreateJobRequest(StrictModel):
    title: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=120),
    ]


class WebhookEvent(StrictModel):
    type: Literal["record.changed"]
    record_id: Annotated[int, Field(gt=0)]


class SessionResponse(BaseModel):
    token: str
    expires_at: int


class ErrorResponse(BaseModel):
    detail: str
    request_id: str


class RecordResponse(BaseModel):
    id: int
    title: str
    created_at: int


class JobResponse(BaseModel):
    id: int
    status: Literal["queued", "succeeded"]
    created_at: int
    result: dict[str, str | int] | None = None


class Principal(BaseModel):
    user_id: int
    username: str
    tenant_id: int
    role: str


ERROR_RESPONSE_DOCS = {
    400: {"model": ErrorResponse, "description": "Request or event is invalid."},
    401: {"model": ErrorResponse, "description": "Authentication or signature is invalid."},
    403: {"model": ErrorResponse, "description": "The caller is not authorized."},
    404: {"model": ErrorResponse, "description": "The requested resource was not found."},
    409: {"model": ErrorResponse, "description": "The request conflicts with current state."},
    413: {"model": ErrorResponse, "description": "The request body exceeds the configured limit."},
    415: {"model": ErrorResponse, "description": "The request media type is unsupported."},
    422: {"model": ErrorResponse, "description": "The request does not satisfy the contract."},
    429: {"model": ErrorResponse, "description": "The caller exceeded the configured rate limit."},
    500: {"model": ErrorResponse, "description": "An unexpected server error occurred."},
    503: {"model": ErrorResponse, "description": "The receiver is not configured."},
}


def documented_errors(*status_codes: int) -> dict[int, dict[str, object]]:
    return {status: ERROR_RESPONSE_DOCS[status] for status in status_codes}


def log_event(event: str, request_id: str, **attributes: str | int | bool) -> None:
    """Emit only explicitly supplied, non-secret fields as a single JSON log record."""
    payload: dict[str, str | int | bool] = {
        "event": event,
        "request_id": request_id,
        **(REQUEST_TRACE_CONTEXT.get() or {}),
    }
    payload.update(attributes)
    LOGGER.info(json.dumps(payload, separators=(",", ":"), sort_keys=True))


def request_trace_context(traceparent: str | None) -> tuple[str, str, str | None]:
    """Extract a version-00 trace ID or start a new trace; always create a local span ID."""
    parent_span_id = None
    match = TRACEPARENT_PATTERN.fullmatch(traceparent or "")
    if match:
        incoming_trace_id, incoming_parent_id, _ = match.groups()
        if incoming_trace_id != "0" * 32 and incoming_parent_id != "0" * 16:
            trace_id = incoming_trace_id
            parent_span_id = incoming_parent_id
        else:
            trace_id = uuid4().hex
    else:
        trace_id = uuid4().hex
    return trace_id, secrets.token_hex(8), parent_span_id


def create_app(
    database_path: str | Path | None = None,
    *,
    login_max_attempts: int = 5,
    token_lifetime_seconds: int = TOKEN_LIFETIME_SECONDS,
    webhook_secret: str | None = None,
) -> FastAPI:
    configured_path = database_path or os.environ.get("ENGINEERING_STANDARD_DB")
    default_path = Path(__file__).resolve().parents[2] / "secure-demo.sqlite3"
    db_path = Path(configured_path).resolve() if configured_path else default_path
    if login_max_attempts < 1 or token_lifetime_seconds < 1:
        raise ValueError("login and token lifetime settings must be positive")
    configured_webhook_secret = webhook_secret or os.environ.get(
        "ENGINEERING_STANDARD_WEBHOOK_SECRET"
    )
    if configured_webhook_secret is not None and len(configured_webhook_secret) < 32:
        raise ValueError("webhook secret must contain at least 32 characters")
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
    app.state.webhook_secret = configured_webhook_secret
    bearer = HTTPBearer(auto_error=False)

    @app.middleware("http")
    async def add_safe_response_envelope(request: Request, call_next):
        request_id = str(uuid4())
        trace_id, span_id, parent_span_id = request_trace_context(
            request.headers.get("traceparent")
        )
        trace_fields = {"trace_id": trace_id, "span_id": span_id}
        if parent_span_id is not None:
            trace_fields["parent_span_id"] = parent_span_id
        trace_token = REQUEST_TRACE_CONTEXT.set(trace_fields)
        request.state.request_id = request_id
        request.state.trace_id = trace_id
        started = time.monotonic()
        try:
            try:
                response = await call_next(request)
            except Exception:
                log_event("app.unhandled_error", request_id)
                response = JSONResponse(
                    status_code=500,
                    content={"detail": "Internal server error", "request_id": request_id},
                )
            route = request.scope.get("route")
            log_event(
                "http.request_completed",
                request_id,
                method=request.method,
                route=getattr(route, "path", "unmatched"),
                status_code=response.status_code,
                duration_ms=int((time.monotonic() - started) * 1000),
            )
            response.headers["X-Request-ID"] = request_id
            response.headers["X-Trace-ID"] = trace_id
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Frame-Options"] = "DENY"
            response.headers["Referrer-Policy"] = "no-referrer"
            response.headers["Cache-Control"] = "no-store"
            return response
        finally:
            REQUEST_TRACE_CONTEXT.reset(trace_token)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, _exc: RequestValidationError):
        request_id = request.state.request_id
        log_event("security.request_rejected", request_id, reason="invalid_request")
        return JSONResponse(
            status_code=422,
            content={"detail": "Invalid request", "request_id": request_id},
        )

    @app.exception_handler(HTTPException)
    async def safe_http_error(request: Request, exc: HTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "detail": str(exc.detail),
                "request_id": request.state.request_id,
            },
            headers=exc.headers,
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

    @app.post(
        "/auth/login",
        response_model=SessionResponse,
        responses=documented_errors(401, 429, 422, 500),
    )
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

    @app.post("/auth/logout", status_code=204, responses=documented_errors(401, 500))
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

    @app.get("/auth/me", responses=documented_errors(401, 500))
    def get_me(
        principal: Principal = Depends(current_principal),
    ) -> Principal:
        return principal

    @app.get(
        "/records",
        response_model=list[RecordResponse],
        responses=documented_errors(401, 422, 500),
    )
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

    @app.post(
        "/records",
        response_model=RecordResponse,
        status_code=201,
        responses=documented_errors(401, 403, 409, 422, 500),
    )
    def create_record(
        payload: CreateRecordRequest,
        response: Response,
        idempotency_key: Annotated[
            str, Header(alias="Idempotency-Key", min_length=1, max_length=128)
        ],
        principal: Principal = Depends(require_roles("editor", "admin")),
    ) -> RecordResponse:
        if not IDEMPOTENCY_KEY_PATTERN.fullmatch(idempotency_key):
            raise HTTPException(status_code=422, detail="Invalid Idempotency-Key")
        now = int(time.time())
        canonical_request = json.dumps(
            payload.model_dump(mode="json"), separators=(",", ":"), sort_keys=True
        )
        request_hash = hashlib.sha256(canonical_request.encode("utf-8")).hexdigest()
        with connection(app.state.db_path) as conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                "DELETE FROM idempotency_records WHERE tenant_id = ? AND user_id = ? "
                "AND operation = ? AND idempotency_key = ? AND expires_at <= ?",
                (principal.tenant_id, principal.user_id, "create_record", idempotency_key, now),
            )
            previous = conn.execute(
                "SELECT request_hash, response_json FROM idempotency_records "
                "WHERE tenant_id = ? AND user_id = ? AND operation = ? AND idempotency_key = ?",
                (principal.tenant_id, principal.user_id, "create_record", idempotency_key),
            ).fetchone()
            if previous is not None:
                if previous["request_hash"] != request_hash:
                    raise HTTPException(
                        status_code=409,
                        detail="Idempotency-Key was already used with a different request",
                    )
                record = RecordResponse.model_validate_json(previous["response_json"])
                response.headers["Idempotency-Replayed"] = "true"
                return record

            cursor = conn.execute(
                "INSERT INTO records(tenant_id, title, created_at) VALUES (?, ?, ?)",
                (principal.tenant_id, payload.title, now),
            )
            record_id = cursor.lastrowid
            record = RecordResponse(id=record_id, title=payload.title, created_at=now)
            conn.execute(
                "INSERT INTO idempotency_records "
                "(tenant_id, user_id, operation, idempotency_key, request_hash, response_json, "
                "created_at, expires_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    principal.tenant_id,
                    principal.user_id,
                    "create_record",
                    idempotency_key,
                    request_hash,
                    record.model_dump_json(),
                    now,
                    now + IDEMPOTENCY_RETENTION_SECONDS,
                ),
            )
        return record

    @app.post(
        "/jobs",
        response_model=JobResponse,
        status_code=202,
        responses=documented_errors(401, 403, 422, 500),
    )
    def enqueue_job(
        payload: CreateJobRequest,
        request: Request,
        principal: Principal = Depends(require_roles("editor", "admin")),
    ) -> JobResponse:
        now = int(time.time())
        with connection(app.state.db_path) as conn:
            cursor = conn.execute(
                "INSERT INTO jobs(tenant_id, requested_by, title, status, result_json, "
                "trace_id, created_at, updated_at) VALUES (?, ?, ?, 'queued', NULL, ?, ?, ?)",
                (
                    principal.tenant_id,
                    principal.user_id,
                    payload.title,
                    request.state.trace_id,
                    now,
                    now,
                ),
            )
            job_id = cursor.lastrowid
        log_event(
            "job.accepted",
            request.state.request_id,
            job_id=job_id,
        )
        return JobResponse(id=job_id, status="queued", created_at=now)

    @app.get(
        "/jobs/{job_id}",
        response_model=JobResponse,
        responses=documented_errors(401, 404, 422, 500),
    )
    def get_job(
        job_id: int,
        principal: Principal = Depends(current_principal),
    ) -> JobResponse:
        with connection(app.state.db_path) as conn:
            row = conn.execute(
                "SELECT id, status, result_json, created_at FROM jobs "
                "WHERE id = ? AND tenant_id = ?",
                (job_id, principal.tenant_id),
            ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Job not found")
        result = json.loads(row["result_json"]) if row["result_json"] is not None else None
        return JobResponse(
            id=row["id"], status=row["status"], created_at=row["created_at"], result=result
        )

    @app.post(
        "/webhooks/demo",
        status_code=202,
        responses=documented_errors(400, 401, 409, 413, 415, 500, 503),
    )
    async def receive_demo_webhook(request: Request) -> dict[str, str]:
        secret = app.state.webhook_secret
        if secret is None:
            raise HTTPException(status_code=503, detail="Webhook receiver is not configured")

        event_id = request.headers.get("x-webhook-id", "")
        timestamp_text = request.headers.get("x-webhook-timestamp", "")
        signature = request.headers.get("x-webhook-signature", "")
        if not WEBHOOK_EVENT_ID_PATTERN.fullmatch(event_id):
            raise HTTPException(status_code=400, detail="Invalid webhook event identifier")
        if not re.fullmatch(r"[0-9]{1,12}", timestamp_text):
            raise HTTPException(status_code=401, detail="Invalid webhook signature")
        timestamp = int(timestamp_text)
        now = int(time.time())
        if abs(now - timestamp) > WEBHOOK_CLOCK_SKEW_SECONDS:
            raise HTTPException(status_code=401, detail="Invalid webhook signature")
        if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != (
            "application/json"
        ):
            raise HTTPException(status_code=415, detail="Unsupported webhook content type")
        content_length = request.headers.get("content-length")
        if (
            content_length
            and content_length.isdigit()
            and int(content_length) > MAX_WEBHOOK_BODY_BYTES
        ):
            raise HTTPException(status_code=413, detail="Webhook body is too large")

        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > MAX_WEBHOOK_BODY_BYTES:
                raise HTTPException(status_code=413, detail="Webhook body is too large")

        expected_signature = (
            "v1="
            + hmac.new(
                secret.encode("utf-8"),
                timestamp_text.encode("ascii")
                + b"."
                + event_id.encode("ascii")
                + b"."
                + bytes(body),
                hashlib.sha256,
            ).hexdigest()
        )
        if not re.fullmatch(r"v1=[0-9a-f]{64}", signature) or not hmac.compare_digest(
            signature, expected_signature
        ):
            log_event(
                "security.webhook_rejected",
                request.state.request_id,
                reason="invalid_signature",
            )
            raise HTTPException(status_code=401, detail="Invalid webhook signature")

        try:
            event = WebhookEvent.model_validate_json(bytes(body))
        except ValidationError as exc:
            raise HTTPException(status_code=400, detail="Invalid webhook event") from exc

        payload_json = json.dumps(
            event.model_dump(mode="json"), separators=(",", ":"), sort_keys=True
        )
        body_hash = hashlib.sha256(body).hexdigest()

        def persist_delivery() -> str:
            with connection(app.state.db_path) as conn:
                conn.execute("BEGIN IMMEDIATE")
                previous = conn.execute(
                    "SELECT body_hash FROM webhook_deliveries WHERE provider = ? AND event_id = ?",
                    ("demo-provider", event_id),
                ).fetchone()
                if previous is not None:
                    return "duplicate" if previous["body_hash"] == body_hash else "conflict"
                conn.execute(
                    "INSERT INTO webhook_deliveries "
                    "(provider, event_id, event_type, payload_json, body_hash, received_at) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    ("demo-provider", event_id, event.type, payload_json, body_hash, now),
                )
            return "accepted"

        delivery_status = await run_in_threadpool(persist_delivery)
        if delivery_status == "duplicate":
            log_event(
                "webhook.duplicate",
                request.state.request_id,
                provider="demo-provider",
            )
            return {"status": "duplicate"}
        if delivery_status == "conflict":
            log_event(
                "security.webhook_rejected",
                request.state.request_id,
                reason="event_id_payload_conflict",
            )
            raise HTTPException(status_code=409, detail="Webhook event identifier conflict")
        log_event(
            "webhook.accepted",
            request.state.request_id,
            provider="demo-provider",
            event_type=event.type,
        )
        return {"status": "accepted"}

    @app.get(
        "/records/{record_id}",
        response_model=RecordResponse,
        responses=documented_errors(401, 404, 422, 500),
    )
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

    @app.delete(
        "/records/{record_id}",
        status_code=204,
        responses=documented_errors(401, 403, 404, 422, 500),
    )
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
