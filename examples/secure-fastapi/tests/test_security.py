from __future__ import annotations

import hashlib
import json
import logging

import pytest
from fastapi.testclient import TestClient

from secure_fastapi_demo.app import create_app
from secure_fastapi_demo.database import connection
from secure_fastapi_demo.seed import seed_user

TEST_PASSWORD = "synthetic-test-passphrase-2026"


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("secure-demo") / "demo.sqlite3"
    seed_user(db_path, "Synthetic Tenant One", "admin.one", TEST_PASSWORD, "admin")
    seed_user(db_path, "Synthetic Tenant One", "editor.one", TEST_PASSWORD, "editor")
    seed_user(db_path, "Synthetic Tenant One", "viewer.one", TEST_PASSWORD, "viewer")
    seed_user(db_path, "Synthetic Tenant Two", "editor.two", TEST_PASSWORD, "editor")
    seed_user(db_path, "Synthetic Tenant Two", "admin.two", TEST_PASSWORD, "admin")
    app = create_app(db_path, login_max_attempts=100)
    with TestClient(app) as client:
        yield app, client, db_path


def auth_header(client: TestClient, username: str) -> dict[str, str]:
    response = client.post(
        "/auth/login",
        json={"username": username, "password": TEST_PASSWORD},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['token']}"}


def test_missing_bearer_is_rejected(demo):
    _, client, _ = demo
    response = client.get("/records")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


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
    denied_create = client.post("/records", headers=headers, json={"title": "No permission"})
    assert denied_create.status_code == 403
    assert denied_create.json()["detail"] == "Forbidden"

    editor_headers = auth_header(client, "editor.one")
    record = client.post("/records", headers=editor_headers, json={"title": "Synthetic record"})
    assert record.status_code == 201
    denied_delete = client.delete(f"/records/{record.json()['id']}", headers=editor_headers)
    assert denied_delete.status_code == 403


def test_tenant_scope_hides_other_tenant_records(demo):
    _, client, _ = demo
    tenant_one_headers = auth_header(client, "editor.one")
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
    response = client.post(
        "/records", headers=auth_header(client, "editor.one"), json={"title": title}
    )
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
    title = "quote'; DROP TABLE records; --"
    created = client.post("/records", headers=headers, json={"title": title})
    assert created.status_code == 201
    assert client.get(f"/records/{created.json()['id']}", headers=headers).json()["title"] == title
    with connection(demo[2]) as conn:
        assert conn.execute("SELECT count(*) FROM records").fetchone()[0] >= 1


def test_admin_delete_is_tenant_scoped(demo):
    _, client, _ = demo
    created = client.post(
        "/records", headers=auth_header(client, "editor.one"), json={"title": "Delete target"}
    )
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
