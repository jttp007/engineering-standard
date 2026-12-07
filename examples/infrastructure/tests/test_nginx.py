"""The nginx/ reverse proxy enforces TLS, host names, limits, and headers (compose stack)."""

from __future__ import annotations

import http.client
import json
import os
import socket
import ssl
import subprocess
import time
import warnings
from pathlib import Path

import pytest
from conftest import NGINX_DIR

pytestmark = pytest.mark.usefixtures("nginx_stack")

HOST = "app.example.test"
HTTP_PORT = 18081
HTTPS_PORT = 18443
SECURITY_HEADERS = (
    "Strict-Transport-Security",
    "X-Content-Type-Options",
    "Referrer-Policy",
    "Content-Security-Policy",
)


def tls_context(tls_dir: Path) -> ssl.SSLContext:
    return ssl.create_default_context(cafile=str(tls_dir / "cert.pem"))


def https(
    tls_dir: Path,
    method: str,
    path: str,
    headers: dict[str, str] | None = None,
    body: bytes | None = None,
) -> tuple[int, http.client.HTTPMessage, bytes]:
    """Connect to 127.0.0.1 but send SNI and Host for app.example.test, without DNS or a proxy."""
    raw = socket.create_connection(("127.0.0.1", HTTPS_PORT), timeout=10)
    conn = http.client.HTTPConnection(HOST, HTTPS_PORT, timeout=10)
    conn.sock = tls_context(tls_dir).wrap_socket(raw, server_hostname=HOST)
    try:
        conn.request(method, path, body=body, headers=headers or {})
        response = conn.getresponse()
        return response.status, response.headers, response.read()
    finally:
        conn.close()


def test_configuration_is_valid(tls_dir: Path) -> None:
    output = subprocess.run(
        ["docker", "compose", "--project-directory", str(NGINX_DIR), "exec", "-T", "proxy",
         "nginx", "-t"],
        capture_output=True, text=True, check=False, timeout=60,
        env={**os.environ, "TLS_DIR": str(tls_dir)},
    )  # fmt: skip
    assert output.returncode == 0, output.stderr
    assert "syntax is ok" in output.stderr


def test_proxies_to_the_app_and_hides_versions(tls_dir: Path) -> None:
    status, headers, body = https(tls_dir, "GET", "/")
    assert status == 200
    assert json.loads(body)["service"] == "demo"
    assert headers["Server"] == "nginx"  # no version number
    assert "X-Powered-By" not in headers  # stripped from the upstream response


def test_client_supplied_forwarding_headers_are_not_trusted(tls_dir: Path) -> None:
    status, _, body = https(tls_dir, "GET", "/echo", {"X-Forwarded-For": "203.0.113.9"})
    assert status == 200
    echoed = json.loads(body)
    seen = echoed["headers"]
    assert "203.0.113.9" not in (seen["x-forwarded-for"] or "")
    assert seen["x-forwarded-for"] == seen["x-real-ip"]
    assert seen["x-forwarded-proto"] == "https"
    assert seen["host"] == HOST
    # HTTP/1.1 with an empty Connection header is what allows upstream keepalive.
    assert echoed["protocol"] == "HTTP/1.1"
    assert seen["connection"] is None


@pytest.mark.parametrize("path", ["/", "/missing", "/static/app.js"])
def test_security_headers_on_success_and_error_responses(tls_dir: Path, path: str) -> None:
    _, headers, _ = https(tls_dir, "GET", path)
    for name in SECURITY_HEADERS:
        assert headers[name], f"{name} missing on {path}"


def test_location_with_its_own_headers_keeps_the_security_headers(tls_dir: Path) -> None:
    _, headers, _ = https(tls_dir, "GET", "/static/app.js")
    assert headers["Cache-Control"] == "public, max-age=31536000, immutable"
    assert headers["Strict-Transport-Security"].startswith("max-age=")


def test_oversized_body_and_headers_are_rejected(tls_dir: Path) -> None:
    status, headers, _ = https(tls_dir, "POST", "/", body=b"x" * (2 * 1024 * 1024))
    assert status == 413
    assert headers["Strict-Transport-Security"]  # "always" also applies to errors
    status, _, _ = https(tls_dir, "GET", "/", {"X-Large": "a" * 9000})
    assert status == 400


def test_status_page_is_not_public(tls_dir: Path) -> None:
    status, _, _ = https(tls_dir, "GET", "/nginx_status")
    assert status == 403


def test_plain_http_redirects_and_unknown_hosts_get_nothing() -> None:
    conn = http.client.HTTPConnection("127.0.0.1", HTTP_PORT, timeout=10)
    conn.request("GET", "/path?q=1", headers={"Host": HOST})
    response = conn.getresponse()
    assert response.status == 308
    assert response.headers["Location"] == f"https://{HOST}/path?q=1"
    conn.close()

    conn = http.client.HTTPConnection("127.0.0.1", HTTP_PORT, timeout=10)
    conn.request("GET", "/", headers={"Host": "attacker.example"})
    with pytest.raises(http.client.RemoteDisconnected):
        conn.getresponse()  # 444: nginx closes the connection without a response
    conn.close()


def test_unknown_sni_is_refused_during_the_handshake(tls_dir: Path) -> None:
    raw = socket.create_connection(("127.0.0.1", HTTPS_PORT), timeout=10)
    context = tls_context(tls_dir)
    context.check_hostname = False
    with pytest.raises(ssl.SSLError, match="UNRECOGNIZED_NAME"):
        context.wrap_socket(raw, server_hostname="other.example.test")
    raw.close()


def test_tls_1_3_is_accepted_and_tls_1_1_is_refused(tls_dir: Path) -> None:
    context = tls_context(tls_dir)
    context.minimum_version = ssl.TLSVersion.TLSv1_3
    with context.wrap_socket(
        socket.create_connection(("127.0.0.1", HTTPS_PORT), timeout=10), server_hostname=HOST
    ) as tls:
        assert tls.version() == "TLSv1.3"

    old = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    old.load_verify_locations(str(tls_dir / "cert.pem"))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        old.minimum_version = ssl.TLSVersion.TLSv1
        old.maximum_version = ssl.TLSVersion.TLSv1_1
    old.set_ciphers("ALL:@SECLEVEL=0")  # let the client offer TLS 1.1 so the server must refuse it
    raw = socket.create_connection(("127.0.0.1", HTTPS_PORT), timeout=10)
    with pytest.raises(ssl.SSLError, match="PROTOCOL_VERSION"):
        old.wrap_socket(raw, server_hostname=HOST)
    raw.close()


def test_rate_limit_returns_429(tls_dir: Path) -> None:
    # Runs last in this module: it empties the per-client bucket (5 r/s, burst 10).
    statuses = [https(tls_dir, "GET", "/healthz")[0] for _ in range(30)]
    assert statuses[0] == 200
    assert 429 in statuses
    assert set(statuses) <= {200, 429}
    time.sleep(3)  # let the bucket drain for anything that runs afterwards
