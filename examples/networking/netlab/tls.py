"""TLS contexts with safe defaults, a small HTTPS server for tests, and certificate checks."""

from __future__ import annotations

import datetime as dt
import http.server
import socket
import ssl
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from .certs import Issued


def server_context(
    identity: Issued,
    *,
    client_ca: Path | None = None,
    minimum: ssl.TLSVersion = ssl.TLSVersion.TLSv1_2,
) -> ssl.SSLContext:
    """TLS 1.2 or newer; with ``client_ca``, every client must present a certificate it issued."""
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = minimum
    context.load_cert_chain(identity.cert_path, identity.key_path)
    if client_ca is not None:
        context.verify_mode = ssl.CERT_REQUIRED
        context.load_verify_locations(cafile=client_ca)
    return context


def client_context(trusted_ca: Path, *, identity: Issued | None = None) -> ssl.SSLContext:
    """Verify the server's chain against ``trusted_ca`` only, and check the host name.

    ``create_default_context`` turns on chain verification and host-name checking; passing a CA
    file means the system trust store is not loaded, so only the private CA is trusted.
    """
    context = ssl.create_default_context(cafile=str(trusted_ca))
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    # Python's default falls back to the subject common name when a certificate has no subject
    # alternative name; browsers and Go do not. Match names against the SAN extension only.
    context.hostname_checks_common_name = False
    if identity is not None:
        context.load_cert_chain(identity.cert_path, identity.key_path)
    return context


def _common_name(peer: object) -> str:
    """The subject CN of a verified client certificate, as ``getpeercert()`` returns it."""
    if not isinstance(peer, dict):
        return ""
    for rdn in peer.get("subject", ()):
        for key, value in rdn:
            if key == "commonName":
                return str(value)
    return ""


class _Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        peer = self.connection.getpeercert() if isinstance(self.connection, ssl.SSLSocket) else None
        body = f"hello {_common_name(peer) or 'anonymous'}\n".encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        return


class _TLSServer(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, context: ssl.SSLContext) -> None:
        super().__init__(("127.0.0.1", 0), _Handler)
        self.context = context
        self.versions: list[str | None] = []

    def get_request(self) -> tuple[ssl.SSLSocket, object]:
        sock, address = self.socket.accept()
        sock.settimeout(5)
        tls = self.context.wrap_socket(sock, server_side=True, do_handshake_on_connect=False)
        try:
            tls.do_handshake()
        except OSError:
            _close_after_alert(tls)
            raise
        self.versions.append(tls.version())
        return tls, address

    def handle_error(self, request: object, client_address: object) -> None:
        return  # failed handshakes are expected in these tests


def _close_after_alert(tls: ssl.SSLSocket) -> None:
    """Close without discarding the TLS alert that explains the failure.

    Closing a socket that still holds unread client data makes the kernel send a reset, and the
    client may then see "connection reset" instead of the alert. Shut down the write side first
    and drain briefly (a lingering close, as nginx does).
    """
    raw = socket.socket(fileno=tls.detach())
    try:
        raw.shutdown(socket.SHUT_WR)
        raw.settimeout(1)
        while raw.recv(65536):
            pass
    except OSError:
        pass
    finally:
        raw.close()


@contextmanager
def https_server(context: ssl.SSLContext) -> Iterator[_TLSServer]:
    """Serve HTTPS on 127.0.0.1 on a free port until the block exits."""
    server = _TLSServer(context)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()


def get(port: int, context: ssl.SSLContext, host: str = "localhost") -> str:
    """GET / over HTTPS from 127.0.0.1, presenting ``host`` for SNI and the host-name check."""
    request = f"GET / HTTP/1.1\r\nHost: {host}\r\nConnection: close\r\n\r\n".encode()
    with (
        socket.create_connection(("127.0.0.1", port), timeout=5) as raw,
        context.wrap_socket(raw, server_hostname=host) as tls,
    ):
        tls.sendall(request)
        response = b""
        while chunk := tls.recv(4096):
            response += chunk
    head, _, body = response.partition(b"\r\n\r\n")
    if not head.startswith(b"HTTP/1.") or b" 200 " not in head.split(b"\r\n", 1)[0]:
        raise ConnectionError(f"unexpected response: {head[:80]!r}")
    return body.decode()


def renewal_due(not_before: dt.datetime, not_after: dt.datetime, now: dt.datetime) -> bool:
    """Renew once two thirds of the lifetime has passed, whatever the lifetime is.

    A fixed "30 days before expiry" rule breaks when lifetimes shrink (200 days in 2026, 100 in
    2027, 47 in 2029 for public certificates); a fraction of the lifetime keeps working.
    """
    lifetime = not_after - not_before
    return now >= not_before + lifetime * 2 / 3


def presented_validity(
    port: int, context: ssl.SSLContext, host: str
) -> tuple[dt.datetime, dt.datetime]:
    """Connect, verify, and return the validity period of the certificate the server presents.

    Monitor what clients actually receive, not the file you think is deployed.
    """
    with (
        socket.create_connection(("127.0.0.1", port), timeout=5) as raw,
        context.wrap_socket(raw, server_hostname=host) as tls,
    ):
        peer = tls.getpeercert()
    not_before, not_after = (peer or {}).get("notBefore"), (peer or {}).get("notAfter")
    if not isinstance(not_before, str) or not isinstance(not_after, str):
        raise ssl.SSLError("the server presented no verified certificate")
    return (
        dt.datetime.fromtimestamp(ssl.cert_time_to_seconds(not_before), dt.UTC),
        dt.datetime.fromtimestamp(ssl.cert_time_to_seconds(not_after), dt.UTC),
    )
