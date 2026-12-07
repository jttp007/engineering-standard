from __future__ import annotations

import ipaddress
import re
import shlex
import sqlite3
import subprocess
import sys
from collections.abc import Iterator, Sequence
from pathlib import Path

import pytest

from dev.secure import (
    BlockedUrlError,
    Destination,
    UnsafePathError,
    UploadRejectedError,
    accept_upload,
    check_outbound_url,
    echo_argument,
    escape_like,
    find_user_id,
    follow_redirect,
    safe_join,
    search_by_prefix,
)

# --- Paths -----------------------------------------------------------------


@pytest.fixture
def base(tmp_path: Path) -> Path:
    root = tmp_path / "data"
    (root / "reports").mkdir(parents=True)
    (root / "reports" / "q1.txt").write_text("ok")
    sibling = tmp_path / "data2"
    sibling.mkdir()
    (sibling / "secret.txt").write_text("secret")
    (root / "outside").symlink_to(sibling, target_is_directory=True)
    (root / "inside").symlink_to(root / "reports", target_is_directory=True)
    return root


def test_safe_join_allows_paths_inside_the_base(base: Path) -> None:
    assert safe_join(base, "reports/q1.txt").read_text() == "ok"
    assert safe_join(base, "reports/../reports/q1.txt") == base.resolve() / "reports" / "q1.txt"
    assert safe_join(base, "inside/q1.txt").read_text() == "ok"  # symlink that stays inside
    assert safe_join(base, "new/file.txt") == base.resolve() / "new" / "file.txt"


@pytest.mark.parametrize(
    ("user_path", "message"),
    [
        ("../data2/secret.txt", "escapes"),  # a string prefix check would accept this sibling
        ("reports/../../data2/secret.txt", "escapes"),
        ("outside/secret.txt", "escapes"),  # symlink pointing out of the base
        ("..", "escapes"),
        ("/etc/passwd", "absolute"),
        ("reports\\..\\..\\data2\\secret.txt", "forbidden character"),
        ("reports/q1.txt\x00.png", "forbidden character"),
    ],
)
def test_safe_join_refuses_escapes(base: Path, user_path: str, message: str) -> None:
    with pytest.raises(UnsafePathError, match=message):
        safe_join(base, user_path)


def test_safe_join_requires_an_existing_base(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        safe_join(tmp_path / "missing", "a.txt")


# --- Uploads ---------------------------------------------------------------

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
PDF = b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n"
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 16


@pytest.mark.parametrize(
    ("filename", "content", "content_type", "extension"),
    [
        ("photo.png", PNG, "image/png", ".png"),
        ("PHOTO.PNG", PNG, "image/png", ".png"),
        ("scan.pdf", PDF, "application/pdf", ".pdf"),
        ("me.jpeg", JPG, "image/jpeg", ".jpeg"),
        ("shell.php.png", PNG, "image/png", ".png"),
        ("..\\..\\avatar.png", PNG, "image/png", ".png"),
    ],
)
def test_accepted_uploads_get_a_generated_name_and_a_known_type(
    filename: str, content: bytes, content_type: str, extension: str
) -> None:
    stored = accept_upload(filename, content, max_bytes=1024)
    assert re.fullmatch(r"[0-9a-f]{32}" + re.escape(extension), stored.name)
    assert stored.content_type == content_type
    assert stored.size == len(content)


def test_generated_names_do_not_repeat() -> None:
    names = {accept_upload("a.png", PNG, max_bytes=1024).name for _ in range(200)}
    assert len(names) == 200


@pytest.mark.parametrize(
    ("filename", "content", "message"),
    [
        ("a.png", b"", "file is empty"),
        ("a.png", PNG + b"\x00" * 1001, "file is too large"),
        ("a.php", b"<?php system($_GET['c']);", "file type is not allowed"),
        ("a.svg", b"<svg onload=alert(1)>", "file type is not allowed"),
        ("a.png.php", PNG, "file type is not allowed"),
        ("noextension", PNG, "file type is not allowed"),
        ("a.png", b"<?php system($_GET['c']);", "file content does not match its type"),
        ("a.pdf", PNG, "file content does not match its type"),
        ("a.jpg", b"\xff\xd8", "file content does not match its type"),
    ],
)
def test_rejected_uploads(filename: str, content: bytes, message: str) -> None:
    with pytest.raises(UploadRejectedError, match=message):
        accept_upload(filename, content, max_bytes=1024)


def test_size_limit_is_inclusive() -> None:
    assert accept_upload("a.png", PNG, max_bytes=len(PNG)).size == len(PNG)
    with pytest.raises(UploadRejectedError, match="too large"):
        accept_upload("a.png", PNG + b"\x00", max_bytes=len(PNG))


# --- Outbound URLs ---------------------------------------------------------

ALLOWED = frozenset({"api.partner.example", "files.partner.example"})
PUBLIC_V4 = "93.184.215.14"
PUBLIC_V6 = "2606:4700::1111"


def resolver(*answers: str) -> FakeResolver:
    return FakeResolver(list(answers))


class FakeResolver:
    def __init__(self, answers: list[str]) -> None:
        self.answers = answers
        self.queries: list[str] = []

    def __call__(self, host: str) -> Sequence[str]:
        self.queries.append(host)
        return self.answers


def test_allowed_url_returns_the_addresses_to_connect_to() -> None:
    resolve = resolver(PUBLIC_V4, PUBLIC_V6)
    destination = check_outbound_url(
        "https://API.partner.example./v1/items?id=1", allowed_hosts=ALLOWED, resolve=resolve
    )
    assert destination.host == "api.partner.example"
    assert destination.addresses == (
        ipaddress.ip_address(PUBLIC_V4),
        ipaddress.ip_address(PUBLIC_V6),
    )
    assert resolve.queries == ["api.partner.example"]


def test_explicit_port_443_is_allowed() -> None:
    assert check_outbound_url(
        "https://api.partner.example:443/", allowed_hosts=ALLOWED, resolve=resolver(PUBLIC_V4)
    )


@pytest.mark.parametrize(
    ("url", "message"),
    [
        ("http://api.partner.example/", "only https"),
        ("file:///etc/passwd", "only https"),
        ("gopher://api.partner.example/", "only https"),
        ("//api.partner.example/", "only https"),
        ("https://evil.example/", "host is not allowed"),
        ("https://api.partner.example.evil.example/", "host is not allowed"),
        ("https://evilapi.partner.example/", "host is not allowed"),
        ("https://partner.example/", "host is not allowed"),
        ("https://169.254.169.254/latest/meta-data/", "host is not allowed"),
        ("https://[::1]/", "host is not allowed"),
        ("https://api.partner.example@evil.example/", "credentials"),
        ("https://user:pass@api.partner.example/", "credentials"),
        ("https://api.partner.example:8443/", "port is not allowed"),
        ("https://api.partner.example:0/", "port is not allowed"),
        ("https://api.partner.example:99999/", "invalid port"),
        ("https://api.partner.example\\@evil.example/", "malformed"),
        ("https://api.partner.example/\r\nHost: evil", "malformed"),
        ("https://api.partner.example/ a", "malformed"),
        ("https://api.partner.example/" + "a" * 2048, "malformed"),
    ],
)
def test_blocked_urls(url: str, message: str) -> None:
    resolve = resolver(PUBLIC_V4)
    with pytest.raises(BlockedUrlError, match=message):
        check_outbound_url(url, allowed_hosts=ALLOWED, resolve=resolve)
    assert resolve.queries == []  # nothing is resolved before the static checks pass


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1",
        "10.0.0.5",
        "172.16.0.1",
        "192.168.1.1",
        "169.254.169.254",  # cloud metadata
        "100.64.0.1",  # carrier-grade NAT
        "0.0.0.0",  # noqa: S104 - an address to block, not to bind
        "255.255.255.255",
        "224.0.1.1",  # multicast counts as global
        "::1",
        "fd00::1",
        "fd00:ec2::254",  # AWS metadata over IPv6
        "fe80::1",
        "ff0e::1",  # global-scope multicast
        "::ffff:127.0.0.1",  # IPv4-mapped
        "64:ff9b::a9fe:a9fe",  # NAT64 for 169.254.169.254; counts as global on its own
        "64:ff9b::7f00:1",
    ],
)
def test_allowed_host_resolving_to_an_internal_address_is_blocked(address: str) -> None:
    with pytest.raises(BlockedUrlError, match="destination address is not allowed"):
        check_outbound_url(
            "https://api.partner.example/",
            allowed_hosts=ALLOWED,
            resolve=resolver(PUBLIC_V4, address),  # one bad answer is enough
        )


def test_nat64_of_a_public_address_is_allowed() -> None:
    destination = check_outbound_url(
        "https://api.partner.example/",
        allowed_hosts=ALLOWED,
        resolve=resolver("64:ff9b::5db8:d70e"),
    )
    assert destination.addresses == (ipaddress.ip_address(PUBLIC_V4),)


def test_ipv4_mapped_addresses_are_checked_as_ipv4() -> None:
    destination = check_outbound_url(
        "https://api.partner.example/",
        allowed_hosts=ALLOWED,
        resolve=resolver("::ffff:" + PUBLIC_V4),
    )
    assert destination.addresses == (ipaddress.ip_address(PUBLIC_V4),)


def test_host_without_addresses_is_blocked() -> None:
    with pytest.raises(BlockedUrlError, match="did not resolve"):
        check_outbound_url(
            "https://api.partner.example/", allowed_hosts=ALLOWED, resolve=resolver()
        )


def start() -> Destination:
    return check_outbound_url(
        "https://api.partner.example/v1/export", allowed_hosts=ALLOWED, resolve=resolver(PUBLIC_V4)
    )


def test_relative_and_allowed_redirects_are_followed() -> None:
    hop = follow_redirect(
        start(), "/v2/export", allowed_hosts=ALLOWED, resolve=resolver(PUBLIC_V4), hops_left=3
    )
    assert hop.url == "https://api.partner.example/v2/export"
    hop = follow_redirect(
        hop,
        "https://files.partner.example/f/1",
        allowed_hosts=ALLOWED,
        resolve=resolver(PUBLIC_V4),
        hops_left=2,
    )
    assert hop.host == "files.partner.example"


@pytest.mark.parametrize(
    ("location", "answers", "message"),
    [
        ("http://api.partner.example/v2", (PUBLIC_V4,), "only https"),
        ("https://169.254.169.254/latest/meta-data/", (PUBLIC_V4,), "host is not allowed"),
        ("//evil.example/x", (PUBLIC_V4,), "host is not allowed"),
        ("https://files.partner.example/", ("10.0.0.7",), "address is not allowed"),
    ],
)
def test_redirects_are_checked_like_the_first_url(
    location: str, answers: tuple[str, ...], message: str
) -> None:
    with pytest.raises(BlockedUrlError, match=message):
        follow_redirect(
            start(), location, allowed_hosts=ALLOWED, resolve=resolver(*answers), hops_left=3
        )


def test_redirect_hops_are_bounded() -> None:
    with pytest.raises(BlockedUrlError, match="too many redirects"):
        follow_redirect(
            start(), "/v2", allowed_hosts=ALLOWED, resolve=resolver(PUBLIC_V4), hops_left=0
        )


# --- Processes -------------------------------------------------------------

HOSTILE = ["x; touch {marker}", "$(touch {marker})", "`touch {marker}`", "a && touch {marker}"]


@pytest.mark.parametrize("template", HOSTILE)
def test_arguments_stay_literal_without_a_shell(tmp_path: Path, template: str) -> None:
    marker = tmp_path / "pwned"
    value = template.format(marker=marker)
    assert echo_argument(value) == value
    assert not marker.exists()


def test_option_like_values_are_still_one_argument() -> None:
    assert echo_argument("--help") == "--help"
    assert echo_argument("-c") == "-c"


def test_the_same_value_through_a_shell_runs_the_injected_command(tmp_path: Path) -> None:
    # The anti-pattern, kept in the test so the difference is demonstrated, not claimed.
    marker = tmp_path / "pwned"
    value = f"x; touch {marker}"
    subprocess.run(  # noqa: S602 - deliberate, to show the injection
        f"{shlex.quote(sys.executable)} -c pass {value}", shell=True, check=True, timeout=10
    )
    assert marker.exists()


# --- SQL -------------------------------------------------------------------


@pytest.fixture
def conn() -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(":memory:")
    connection.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT UNIQUE NOT NULL)")
    connection.executemany(
        "INSERT INTO users (email) VALUES (?)",
        [("ana@example.com",), ("ben@example.com",), ("a_b@example.com",), ("100%@example.com",)],
    )
    yield connection
    connection.close()


def test_parameters_keep_values_out_of_the_sql(conn: sqlite3.Connection) -> None:
    assert find_user_id(conn, "ana@example.com") == 1
    assert find_user_id(conn, "' OR '1'='1") is None
    assert find_user_id(conn, "x'; DROP TABLE users; --") is None
    assert conn.execute("SELECT count(*) FROM users").fetchone() == (4,)


def test_like_wildcards_in_user_input_are_literal(conn: sqlite3.Connection) -> None:
    assert search_by_prefix(conn, "a") == ["a_b@example.com", "ana@example.com"]
    assert search_by_prefix(conn, "a_") == ["a_b@example.com"]  # `_` would match "an"
    assert search_by_prefix(conn, "%") == []  # `%` would match every row
    assert search_by_prefix(conn, "100%") == ["100%@example.com"]
    assert search_by_prefix(conn, "\\") == []
    assert escape_like("50%_\\") == "50\\%\\_\\\\"


def test_search_results_are_bounded(conn: sqlite3.Connection) -> None:
    assert len(search_by_prefix(conn, "", limit=2)) == 2
