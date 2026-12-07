"""Handling untrusted paths, uploads, URLs, shell arguments, and SQL values.

Each function keeps data as data: a path cannot leave its base directory, an
upload is identified by its content and stored under a generated name, an
outbound URL must reach an allowed host on a public address, an argument
never reaches a shell, and a search term never becomes SQL.
"""

from __future__ import annotations

import ipaddress
import secrets
import sqlite3
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from urllib.parse import urljoin, urlsplit


class UnsafePathError(ValueError):
    pass


class UploadRejectedError(ValueError):
    pass


class BlockedUrlError(ValueError):
    pass


# --- Paths -----------------------------------------------------------------


def safe_join(base: Path, user_path: str) -> Path:
    """Resolve `user_path` under `base`, following symlinks, or refuse."""
    if "\x00" in user_path or "\\" in user_path:
        raise UnsafePathError("path contains a forbidden character")
    relative = PurePosixPath(user_path)
    if relative.is_absolute():
        raise UnsafePathError("absolute paths are not allowed")
    root = base.resolve(strict=True)
    target = (root / relative).resolve()
    # Compare path components, not strings: "/srv/data2" starts with "/srv/data".
    if not target.is_relative_to(root):
        raise UnsafePathError("path escapes the base directory")
    return target


# --- Uploads ---------------------------------------------------------------

_SIGNATURES: dict[str, tuple[bytes, str]] = {
    ".png": (b"\x89PNG\r\n\x1a\n", "image/png"),
    ".jpg": (b"\xff\xd8\xff", "image/jpeg"),
    ".jpeg": (b"\xff\xd8\xff", "image/jpeg"),
    ".pdf": (b"%PDF-", "application/pdf"),
}


@dataclass(frozen=True, slots=True)
class StoredUpload:
    name: str  # generated; the client's filename is never used as a path
    content_type: str  # from the allowlist, never from the client
    size: int


def _random_name() -> str:
    return secrets.token_hex(16)


def accept_upload(
    filename: str,
    content: bytes,
    *,
    max_bytes: int,
    new_name: Callable[[], str] = _random_name,
) -> StoredUpload:
    if not content:
        raise UploadRejectedError("file is empty")
    if len(content) > max_bytes:
        raise UploadRejectedError("file is too large")
    extension = PurePosixPath(filename.replace("\\", "/")).suffix.lower()
    expected = _SIGNATURES.get(extension)
    if expected is None:
        raise UploadRejectedError("file type is not allowed")
    signature, content_type = expected
    if not content.startswith(signature):
        raise UploadRejectedError("file content does not match its type")
    return StoredUpload(new_name() + extension, content_type, len(content))


# --- Outbound URLs (SSRF) ----------------------------------------------------

Resolver = Callable[[str], Sequence[str]]
IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address
_NAT64 = ipaddress.IPv6Network("64:ff9b::/96")
MAX_URL_CHARS = 2048


@dataclass(frozen=True, slots=True)
class Destination:
    url: str
    host: str
    addresses: tuple[IPAddress, ...]  # connect to these, so DNS cannot change the answer


def _embedded_ipv4(address: IPAddress) -> IPAddress:
    if isinstance(address, ipaddress.IPv6Address):
        if address.ipv4_mapped is not None:  # ::ffff:127.0.0.1
            return address.ipv4_mapped
        if address in _NAT64:  # 64:ff9b::a9fe:a9fe reaches 169.254.169.254 through NAT64
            return ipaddress.IPv4Address(int(address) & 0xFFFFFFFF)
    return address


def check_outbound_url(
    url: str, *, allowed_hosts: frozenset[str], resolve: Resolver
) -> Destination:
    """Allow only https to an allowlisted host whose every address is public."""
    if len(url) > MAX_URL_CHARS or "\\" in url or any(ord(c) <= 0x20 for c in url):
        raise BlockedUrlError("malformed URL")
    parts = urlsplit(url)
    if parts.scheme != "https":
        raise BlockedUrlError("only https is allowed")
    if "@" in parts.netloc:
        raise BlockedUrlError("credentials in URLs are not allowed")
    try:
        port = parts.port
    except ValueError:
        raise BlockedUrlError("invalid port") from None
    if port not in (None, 443):
        raise BlockedUrlError("port is not allowed")
    host = (parts.hostname or "").removesuffix(".")  # hostname is already lower-case
    if host not in allowed_hosts:
        raise BlockedUrlError("host is not allowed")
    addresses: list[IPAddress] = []
    for raw in resolve(host):
        address = _embedded_ipv4(ipaddress.ip_address(raw))
        if not address.is_global or address.is_multicast:
            raise BlockedUrlError("destination address is not allowed")
        addresses.append(address)
    if not addresses:
        raise BlockedUrlError("host did not resolve")
    return Destination(url, host, tuple(addresses))


def follow_redirect(
    current: Destination,
    location: str,
    *,
    allowed_hosts: frozenset[str],
    resolve: Resolver,
    hops_left: int,
) -> Destination:
    """Check a redirect target exactly like the first URL; the hop count is bounded.

    Prefer turning redirects off in the HTTP client. Use this only where a
    redirect is part of the contract, such as a partner's download link.
    """
    if hops_left <= 0:
        raise BlockedUrlError("too many redirects")
    return check_outbound_url(
        urljoin(current.url, location), allowed_hosts=allowed_hosts, resolve=resolve
    )


# --- Processes -------------------------------------------------------------

_ECHO = "import sys; sys.stdout.write(sys.argv[1])"


def echo_argument(value: str, *, timeout: float = 10.0) -> str:
    """Pass `value` to a child process as one argument; no shell ever parses it."""
    completed = subprocess.run(  # noqa: S603 - fixed program and argument list, no shell
        [sys.executable, "-I", "-c", _ECHO, value],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=True,
    )
    return completed.stdout


# --- SQL -------------------------------------------------------------------


def find_user_id(conn: sqlite3.Connection, email: str) -> int | None:
    row = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
    return None if row is None else int(row[0])


def escape_like(term: str) -> str:
    """Make `%` and `_` literal: parameters stop injection, not wildcards."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def search_by_prefix(conn: sqlite3.Connection, prefix: str, *, limit: int = 50) -> list[str]:
    rows = conn.execute(
        "SELECT email FROM users WHERE email LIKE ? ESCAPE '\\' ORDER BY email LIMIT ?",
        (escape_like(prefix) + "%", limit),
    ).fetchall()
    return [str(row[0]) for row in rows]
