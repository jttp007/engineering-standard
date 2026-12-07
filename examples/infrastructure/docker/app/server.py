"""A tiny HTTP service used by the Docker, Nginx, and Linux examples. Standard library only."""

from __future__ import annotations

import json
import os
import signal
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import FrameType

MAX_BODY = 64 * 1024
ECHOED = ("host", "x-forwarded-for", "x-real-ip", "x-forwarded-proto", "connection")


def log(event: str, **fields: object) -> None:
    print(json.dumps({"event": event, **fields}), flush=True)


class Handler(BaseHTTPRequestHandler):
    server_version = "demo"
    sys_version = ""

    def _send(self, status: int, body: dict[str, object]) -> None:
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        # Framework banners like this one should be stripped by the proxy.
        self.send_header("X-Powered-By", "demo-framework/1.0")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        if self.path == "/healthz":
            self._send(200, {"status": "ok"})
        elif self.path in ("/", "/static/app.js"):
            self._send(200, {"service": "demo", "uid": os.getuid(), "path": self.path})
        elif self.path == "/echo":
            headers = {name: self.headers.get(name) for name in ECHOED}
            self._send(200, {"protocol": self.request_version, "headers": headers})
        else:
            self._send(404, {"error": "not_found"})

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            self._send(413, {"error": "too_large"})
            return
        body = self.rfile.read(length)
        self._send(200, {"received": len(body)})

    def log_message(self, format: str, *args: object) -> None:
        log("request", line=format % args)


def main() -> int:
    port = int(os.environ.get("PORT", "8080"))
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)  # noqa: S104 (container listens on all interfaces)
    server.daemon_threads = True

    def stop(signum: int, _frame: FrameType | None) -> None:
        log("shutdown", signal=signal.Signals(signum).name)
        # shutdown() blocks until serve_forever() returns, so call it from another thread.
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    log("listening", port=port, uid=os.getuid())
    server.serve_forever()
    server.server_close()
    log("stopped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
