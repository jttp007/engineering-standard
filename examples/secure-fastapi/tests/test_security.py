from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import secrets
import shutil
import time
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from fastapi.testclient import TestClient

from secure_fastapi_demo.database import connection
from secure_fastapi_demo.seed import seed_user
from secure_fastapi_demo.worker import process_next_job

TEST_PASSWORD = "synthetic-test-passphrase-2026"
TEST_WEBHOOK_SECRET = "synthetic-webhook-secret-for-local-tests-only"


def import_app_factory_with_temporary_configuration():
    previous_database = os.environ.get("ENGINEERING_STANDARD_DB")
    previous_webhook_secret = os.environ.pop("ENGINEERING_STANDARD_WEBHOOK_SECRET", None)
    with TemporaryDirectory(prefix="secure-fastapi-test-import-") as temporary_directory:
        os.environ["ENGINEERING_STANDARD_DB"] = str(Path(temporary_directory) / "import.sqlite3")
        try:
            from secure_fastapi_demo.app import create_app as app_factory
        finally:
            if previous_database is None:
                os.environ.pop("ENGINEERING_STANDARD_DB", None)
            else:
                os.environ["ENGINEERING_STANDARD_DB"] = previous_database
            if previous_webhook_secret is not None:
                os.environ["ENGINEERING_STANDARD_WEBHOOK_SECRET"] = previous_webhook_secret
    return app_factory


create_app = import_app_factory_with_temporary_configuration()


@pytest.fixture(scope="module")
def seeded_database(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("secure-demo-seed") / "seed.sqlite3"
    seed_user(db_path, "Synthetic Tenant One", "admin.one", TEST_PASSWORD, "admin")
    seed_user(db_path, "Synthetic Tenant One", "editor.one", TEST_PASSWORD, "editor")
    seed_user(db_path, "Synthetic Tenant One", "viewer.one", TEST_PASSWORD, "viewer")
    seed_user(db_path, "Synthetic Tenant Two", "editor.two", TEST_PASSWORD, "editor")
    seed_user(db_path, "Synthetic Tenant Two", "admin.two", TEST_PASSWORD, "admin")
    return db_path


@pytest.fixture
def demo(tmp_path, seeded_database):
    db_path = tmp_path / "demo.sqlite3"
    shutil.copyfile(seeded_database, db_path)
    app = create_app(
        db_path,
        login_max_attempts=100,
        webhook_secret=TEST_WEBHOOK_SECRET,
    )
    with TestClient(app) as client:
        yield app, client, db_path


def auth_header(client: TestClient, username: str) -> dict[str, str]:
    response = client.post(
        "/auth/login",
        json={"username": username, "password": TEST_PASSWORD},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['token']}"}


def create_record(
    client: TestClient,
    username: str,
    title: str,
    *,
    idempotency_key: str | None = None,
):
    headers = auth_header(client, username)
    headers["Idempotency-Key"] = idempotency_key or secrets.token_hex(16)
    return client.post("/records", headers=headers, json={"title": title})


def webhook_headers(event_id: str, body: bytes, *, timestamp: int | None = None):
    sent_at = str(timestamp if timestamp is not None else int(time.time()))
    digest = hmac.new(
        TEST_WEBHOOK_SECRET.encode("utf-8"),
        sent_at.encode("ascii") + b"." + event_id.encode("ascii") + b"." + body,
        hashlib.sha256,
    ).hexdigest()
    return {
        "Content-Type": "application/json",
        "X-Webhook-Id": event_id,
        "X-Webhook-Timestamp": sent_at,
        "X-Webhook-Signature": f"v1={digest}",
    }


def test_missing_bearer_is_rejected(demo):
    _, client, _ = demo
    response = client.get("/records")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert response.json()["request_id"] == response.headers["x-request-id"]


def test_checked_in_openapi_contract_matches_application(demo):
    app, _, _ = demo
    contract_path = Path(__file__).resolve().parents[1] / "openapi.json"
    contract = json.loads(contract_path.read_text(encoding="utf-8"))
    assert contract == app.openapi()
    record_create = contract["paths"]["/records"]["post"]
    key_parameter = next(
        item for item in record_create["parameters"] if item["name"] == "Idempotency-Key"
    )
    assert key_parameter["in"] == "header"
    assert key_parameter["required"] is True
    assert {"409", "422"}.issubset(record_create["responses"])
    assert record_create["responses"]["409"]["content"]["application/json"]["schema"][
        "$ref"
    ].endswith("/ErrorResponse")
    webhook_responses = contract["paths"]["/webhooks/demo"]["post"]["responses"]
    assert {"409", "413", "500", "503"}.issubset(webhook_responses)


def test_bad_password_and_unknown_user_have_same_public_error(demo):
    _, client, _ = demo
    wrong_password = client.post(
        "/auth/login", json={"username": "admin.one", "password": "incorrect"}
    )
    missing_user = client.post(
        "/auth/login", json={"username": "missing.user", "password": "incorrect"}
    )
    assert wrong_password.status_code == missing_user.status_code == 401
    assert wrong_password.json()["detail"] == missing_user.json()["detail"]
    assert wrong_password.json()["detail"] == "Invalid username or password"


def test_session_is_opaque_expiring_and_revocable(demo):
    app, client, db_path = demo
    login = client.post("/auth/login", json={"username": "editor.one", "password": TEST_PASSWORD})
    assert login.status_code == 200
    token = login.json()["token"]
    assert len(token) >= 40
    digest = hashlib.sha256(token.encode("ascii")).hexdigest()
    with connection(db_path) as conn:
        stored = conn.execute("SELECT token_hash FROM sessions").fetchall()
    assert token not in {row["token_hash"] for row in stored}
    assert digest in {row["token_hash"] for row in stored}
    assert login.json()["expires_at"] > 0

    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/auth/me", headers=headers).status_code == 200
    assert client.post("/auth/logout", headers=headers).status_code == 204
    assert client.get("/auth/me", headers=headers).status_code == 401

    token2 = auth_header(client, "editor.one")["Authorization"].split(" ", 1)[1]
    with connection(app.state.db_path) as conn:
        conn.execute(
            "UPDATE sessions SET created_at = 0, expires_at = 1 WHERE token_hash = ?",
            (hashlib.sha256(token2.encode("ascii")).hexdigest(),),
        )
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {token2}"}).status_code == 401


def test_viewer_cannot_create_or_delete(demo):
    _, client, _ = demo
    headers = auth_header(client, "viewer.one")
    headers["Idempotency-Key"] = "viewer-denied-create"
    denied_create = client.post("/records", headers=headers, json={"title": "No permission"})
    assert denied_create.status_code == 403
    assert denied_create.json()["detail"] == "Forbidden"

    editor_headers = auth_header(client, "editor.one")
    editor_headers["Idempotency-Key"] = "editor-create-record"
    record = client.post("/records", headers=editor_headers, json={"title": "Synthetic record"})
    assert record.status_code == 201
    denied_delete = client.delete(f"/records/{record.json()['id']}", headers=editor_headers)
    assert denied_delete.status_code == 403


def test_tenant_scope_hides_other_tenant_records(demo):
    _, client, _ = demo
    tenant_one_headers = auth_header(client, "editor.one")
    tenant_one_headers["Idempotency-Key"] = "tenant-one-create"
    created = client.post(
        "/records", headers=tenant_one_headers, json={"title": "Tenant one record"}
    )
    record_id = created.json()["id"]

    tenant_two_headers = auth_header(client, "editor.two")
    tenant_two_list = client.get("/records", headers=tenant_two_headers).json()
    assert all(record["id"] != record_id for record in tenant_two_list)
    assert client.get(f"/records/{record_id}", headers=tenant_two_headers).status_code == 404
    denied_delete = client.delete(f"/records/{record_id}", headers=auth_header(client, "admin.two"))
    assert denied_delete.status_code == 404


def test_untrusted_role_tenant_and_unknown_fields_are_rejected(demo):
    _, client, _ = demo
    headers = auth_header(client, "editor.one")
    headers["Idempotency-Key"] = "untrusted-fields"
    marker = "UNTRUSTED_TENANT_OR_ROLE_VALUE"
    response = client.post(
        "/records",
        headers=headers,
        json={"title": "Synthetic", "tenant_id": marker, "role": marker},
    )
    assert response.status_code == 422
    assert response.json()["detail"] == "Invalid request"
    assert marker not in response.text


@pytest.mark.parametrize("title", ["   ", "x" * 121])
def test_invalid_record_title_is_rejected_without_echo(demo, title):
    _, client, _ = demo
    headers = auth_header(client, "editor.one")
    headers["Idempotency-Key"] = "invalid-title"
    response = client.post("/records", headers=headers, json={"title": title})
    assert response.status_code == 422
    assert response.json()["detail"] == "Invalid request"
    assert title not in response.text


def test_invalid_login_schema_does_not_echo_password(demo):
    _, client, _ = demo
    password = "synthetic-password-input-that-must-not-be-echoed"
    response = client.post(
        "/auth/login", json={"username": "ab", "password": password, "unexpected": "value"}
    )
    assert response.status_code == 422
    assert response.json()["detail"] == "Invalid request"
    assert password not in response.text


def test_parameterized_values_remain_literal_data(demo):
    _, client, _ = demo
    headers = auth_header(client, "editor.one")
    headers["Idempotency-Key"] = "literal-sql-payload"
    title = "quote'; DROP TABLE records; --"
    created = client.post("/records", headers=headers, json={"title": title})
    assert created.status_code == 201
    assert client.get(f"/records/{created.json()['id']}", headers=headers).json()["title"] == title
    with connection(demo[2]) as conn:
        assert conn.execute("SELECT count(*) FROM records").fetchone()[0] >= 1


def test_admin_delete_is_tenant_scoped(demo):
    _, client, _ = demo
    created = create_record(client, "editor.one", "Delete target")
    record_id = created.json()["id"]
    tenant_two_admin_headers = auth_header(client, "admin.two")
    tenant_one_admin_headers = auth_header(client, "admin.one")
    denied = client.delete(f"/records/{record_id}", headers=tenant_two_admin_headers)
    assert denied.status_code == 404
    assert client.get(f"/records/{record_id}", headers=tenant_one_admin_headers).status_code == 200
    deleted = client.delete(f"/records/{record_id}", headers=tenant_one_admin_headers)
    assert deleted.status_code == 204
    assert client.get(f"/records/{record_id}", headers=tenant_one_admin_headers).status_code == 404


def test_safe_headers_no_debug_and_no_hsts_on_local_http(demo):
    _, client, _ = demo
    response = client.get("/records")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-request-id"]
    assert "strict-transport-security" not in response.headers
    assert client.get("/docs").status_code == 404


def test_unhandled_database_error_is_generic(tmp_path):
    broken_app = create_app(tmp_path / "broken.sqlite3", login_max_attempts=100)
    broken_app.state.db_path = tmp_path  # a directory cannot be opened as a SQLite database
    with TestClient(broken_app) as client:
        response = client.post(
            "/auth/login", json={"username": "admin.one", "password": TEST_PASSWORD}
        )
    assert response.status_code == 500
    assert response.json()["detail"] == "Internal server error"
    assert "sqlite" not in response.text.lower()
    assert "traceback" not in response.text.lower()


def test_login_rate_limit_returns_429_without_credentials_in_log(demo, caplog):
    _, _, db_path = demo
    limited_app = create_app(db_path.parent / "limited.sqlite3", login_max_attempts=1)
    with TestClient(limited_app) as client, caplog.at_level(logging.INFO):
        login_payload = {"username": "unknown.user", "password": TEST_PASSWORD}
        first = client.post("/auth/login", json=login_payload)
        second = client.post("/auth/login", json=login_payload)
    assert first.status_code == 401
    assert second.status_code == 429
    assert TEST_PASSWORD not in caplog.text
    assert "unknown.user" not in caplog.text
    assert "security.login_throttled" in caplog.text


def test_log_contains_no_password_or_raw_token(demo, caplog):
    _, client, _ = demo
    with caplog.at_level(logging.INFO):
        login = client.post(
            "/auth/login", json={"username": "editor.one", "password": TEST_PASSWORD}
        )
        token = login.json()["token"]
        client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
        client.post("/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert TEST_PASSWORD not in caplog.text
    assert token not in caplog.text
    assert "security.authentication_succeeded" in caplog.text
    security_events = [
        record for record in caplog.records if record.name == "secure_fastapi_demo.security"
    ]
    for record in security_events:
        event = json.loads(record.getMessage())
        assert "password" not in event
        assert "token" not in event


def test_idempotent_create_replays_result_and_rejects_key_reuse(demo):
    _, client, db_path = demo
    with connection(db_path) as conn:
        count_before = conn.execute("SELECT count(*) FROM records").fetchone()[0]
    headers = auth_header(client, "editor.one")
    headers["Idempotency-Key"] = "same-create-request"
    first = client.post("/records", headers=headers, json={"title": "One durable create"})
    replay = client.post("/records", headers=headers, json={"title": "One durable create"})
    conflict = client.post("/records", headers=headers, json={"title": "Different request"})

    assert first.status_code == 201
    assert replay.status_code == 201
    assert replay.headers["idempotency-replayed"] == "true"
    assert replay.json() == first.json()
    assert conflict.status_code == 409
    with connection(db_path) as conn:
        assert conn.execute("SELECT count(*) FROM records").fetchone()[0] == count_before + 1


def test_create_requires_valid_idempotency_key(demo):
    _, client, db_path = demo
    with connection(db_path) as conn:
        count_before = conn.execute("SELECT count(*) FROM records").fetchone()[0]
    headers = auth_header(client, "editor.one")
    missing = client.post("/records", headers=headers, json={"title": "No key"})
    headers["Idempotency-Key"] = "contains spaces"
    invalid = client.post("/records", headers=headers, json={"title": "Bad key"})

    assert missing.status_code == 422
    assert invalid.status_code == 422
    with connection(db_path) as conn:
        assert conn.execute("SELECT count(*) FROM records").fetchone()[0] == count_before


def test_job_workflow_is_durable_tenant_scoped_and_repeatable(demo, caplog):
    _, client, db_path = demo
    headers = auth_header(client, "editor.one")
    headers["traceparent"] = "00-0123456789abcdef0123456789abcdef-0123456789abcdef-01"
    with caplog.at_level(logging.INFO):
        accepted = client.post("/jobs", headers=headers, json={"title": "Monthly report"})

    assert accepted.status_code == 202
    assert accepted.json()["status"] == "queued"
    job_id = accepted.json()["id"]
    assert (
        client.get(f"/jobs/{job_id}", headers=auth_header(client, "editor.one")).json()["status"]
        == "queued"
    )
    assert (
        client.get(f"/jobs/{job_id}", headers=auth_header(client, "editor.two")).status_code == 404
    )
    caplog.set_level(logging.INFO, logger="secure_fastapi_demo.worker")
    assert process_next_job(db_path) == job_id
    assert process_next_job(db_path) is None

    completed = client.get(f"/jobs/{job_id}", headers=auth_header(client, "editor.one"))
    assert completed.status_code == 200
    assert completed.json()["status"] == "succeeded"
    assert completed.json()["result"]["message"] == "Processed Monthly report"
    worker_events = [
        json.loads(record.getMessage())
        for record in caplog.records
        if record.name == "secure_fastapi_demo.worker"
    ]
    assert worker_events[0]["trace_id"] == accepted.headers["x-trace-id"]


def test_job_submission_rejects_viewer_and_invalid_payload(demo):
    _, client, db_path = demo
    with connection(db_path) as conn:
        count_before = conn.execute("SELECT count(*) FROM jobs").fetchone()[0]
    denied = client.post("/jobs", headers=auth_header(client, "viewer.one"), json={"title": "No"})
    invalid = client.post("/jobs", headers=auth_header(client, "editor.one"), json={"title": "  "})
    assert denied.status_code == 403
    assert invalid.status_code == 422
    with connection(db_path) as conn:
        assert conn.execute("SELECT count(*) FROM jobs").fetchone()[0] == count_before


def test_request_logs_carry_request_and_w3c_trace_context_without_secrets(demo, caplog):
    _, client, _ = demo
    trace_id = "0123456789abcdef0123456789abcdef"
    parent_span_id = "0123456789abcdef"
    headers = auth_header(client, "viewer.one")
    headers["traceparent"] = f"00-{trace_id}-{parent_span_id}-01"
    bearer = headers["Authorization"]
    with caplog.at_level(logging.INFO, logger="secure_fastapi_demo.security"):
        response = client.get("/records", headers=headers)

    assert response.status_code == 200
    assert response.headers["x-request-id"]
    assert response.headers["x-trace-id"] == trace_id
    events = [
        json.loads(record.getMessage())
        for record in caplog.records
        if record.name == "secure_fastapi_demo.security"
    ]
    completed = next(event for event in events if event["event"] == "http.request_completed")
    assert completed["request_id"] == response.headers["x-request-id"]
    assert completed["trace_id"] == trace_id
    assert completed["parent_span_id"] == parent_span_id
    assert completed["span_id"] != parent_span_id
    assert bearer not in caplog.text


def test_invalid_traceparent_starts_a_new_trace(demo):
    _, client, _ = demo
    response = client.get("/records", headers={"traceparent": "malformed-trace-context"})
    assert response.status_code == 401
    assert len(response.headers["x-trace-id"]) == 32
    assert response.headers["x-trace-id"] != "malformed-trace-context"


def test_signed_webhook_is_durably_accepted_and_duplicate_is_not_reprocessed(demo):
    _, client, db_path = demo
    body = b'{"type":"record.changed","record_id":42}'
    headers = webhook_headers("evt-100", body)
    first = client.post("/webhooks/demo", content=body, headers=headers)
    duplicate = client.post("/webhooks/demo", content=body, headers=headers)

    assert first.status_code == 202
    assert first.json() == {"status": "accepted"}
    assert duplicate.status_code == 202
    assert duplicate.json() == {"status": "duplicate"}
    with connection(db_path) as conn:
        rows = conn.execute("SELECT event_type, payload_json FROM webhook_deliveries").fetchall()
    assert len(rows) == 1
    assert rows[0]["event_type"] == "record.changed"
    assert json.loads(rows[0]["payload_json"]) == {"type": "record.changed", "record_id": 42}


def test_webhook_event_id_cannot_be_reused_for_different_signed_content(demo):
    _, client, db_path = demo
    first_body = b'{"type":"record.changed","record_id":42}'
    changed_body = b'{"type":"record.changed","record_id":43}'
    first = client.post(
        "/webhooks/demo",
        content=first_body,
        headers=webhook_headers("evt-collision", first_body),
    )
    conflict = client.post(
        "/webhooks/demo",
        content=changed_body,
        headers=webhook_headers("evt-collision", changed_body),
    )

    assert first.status_code == 202
    assert conflict.status_code == 409
    with connection(db_path) as conn:
        rows = conn.execute(
            "SELECT payload_json FROM webhook_deliveries WHERE event_id = ?", ("evt-collision",)
        ).fetchall()
    assert len(rows) == 1
    assert json.loads(rows[0]["payload_json"]) == {"type": "record.changed", "record_id": 42}


@pytest.mark.parametrize(
    "failure", ["wrong_signature", "modified_body", "modified_event_id", "stale_timestamp"]
)
def test_webhook_rejects_invalid_signature_body_and_replay_window(demo, failure):
    _, client, db_path = demo
    with connection(db_path) as conn:
        count_before = conn.execute("SELECT count(*) FROM webhook_deliveries").fetchone()[0]
    original = b'{"type":"record.changed","record_id":8}'
    timestamp = int(time.time()) - 600 if failure == "stale_timestamp" else int(time.time())
    headers = webhook_headers("evt-invalid-" + failure, original, timestamp=timestamp)
    body = original
    if failure == "wrong_signature":
        headers["X-Webhook-Signature"] = "v1=" + "0" * 64
    elif failure == "modified_body":
        body = b'{"type":"record.changed","record_id":9}'
    elif failure == "modified_event_id":
        headers["X-Webhook-Id"] = "evt-substituted-id"
    response = client.post("/webhooks/demo", content=body, headers=headers)

    assert response.status_code == 401
    with connection(db_path) as conn:
        assert conn.execute("SELECT count(*) FROM webhook_deliveries").fetchone()[0] == count_before


def test_webhook_rejects_invalid_event_and_oversized_body(demo):
    _, client, db_path = demo
    with connection(db_path) as conn:
        count_before = conn.execute("SELECT count(*) FROM webhook_deliveries").fetchone()[0]
    invalid_event = b'{"type":"unknown","record_id":1}'
    invalid = client.post(
        "/webhooks/demo",
        content=invalid_event,
        headers=webhook_headers("evt-bad-schema", invalid_event),
    )
    oversized = b" " * 16_385
    too_large = client.post(
        "/webhooks/demo",
        content=oversized,
        headers=webhook_headers("evt-large", oversized),
    )

    assert invalid.status_code == 400
    assert too_large.status_code == 413
    with connection(db_path) as conn:
        assert conn.execute("SELECT count(*) FROM webhook_deliveries").fetchone()[0] == count_before


def test_webhook_receiver_fails_closed_without_configured_secret(tmp_path, monkeypatch):
    monkeypatch.delenv("ENGINEERING_STANDARD_WEBHOOK_SECRET", raising=False)
    unconfigured_app = create_app(tmp_path / "no-webhook-secret.sqlite3")
    with TestClient(unconfigured_app) as client:
        response = client.post("/webhooks/demo", json={"type": "record.changed", "record_id": 1})
    assert response.status_code == 503
