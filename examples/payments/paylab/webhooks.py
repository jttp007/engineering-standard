"""Verify signed webhook deliveries and process each event once.

The signature scheme is the one Stripe documents for its ``Stripe-Signature``
header: ``t=<unix seconds>`` plus one or more ``v1=<hex HMAC-SHA256>`` over
``"<t>.<raw body>"``. Other providers use different headers and encodings, but
the checks are the same: raw body, constant-time comparison, every active
secret during rotation, a recency window, and de-duplication by event ID.
"""

from __future__ import annotations

import hashlib
import hmac
from collections.abc import Sequence

DEFAULT_TOLERANCE_SECONDS = 300


class SignatureError(ValueError):
    """The delivery is not authentic or not fresh. Answer 400 and log no secrets."""


def sign(payload: bytes, secret: bytes, timestamp: int) -> str:
    """Build a header the way the sender does (used by tests and local tools)."""
    mac = hmac.new(secret, f"{timestamp}.".encode() + payload, hashlib.sha256)
    return f"t={timestamp},v1={mac.hexdigest()}"


def _parse(header: str) -> tuple[int, list[bytes]]:
    timestamp: int | None = None
    signatures: list[bytes] = []
    for item in header.split(","):
        prefix, separator, value = item.strip().partition("=")
        if not separator:
            continue
        if prefix == "t":
            if timestamp is not None or not (value.isascii() and value.isdigit()):
                raise SignatureError("malformed signature header")
            timestamp = int(value)
        elif prefix == "v1":
            signatures.append(value.encode("utf-8"))
        # Everything else (v0 test signatures, debug fields, future schemes)
        # is ignored, so an attacker cannot downgrade the scheme.
    if timestamp is None or not signatures:
        raise SignatureError("signature header lacks a timestamp or a v1 signature")
    return timestamp, signatures


def verify(
    payload: bytes,
    header: str,
    secrets: Sequence[bytes],
    now: int,
    tolerance: int = DEFAULT_TOLERANCE_SECONDS,
) -> int:
    """Return the signed timestamp if ``payload`` is authentic and fresh.

    ``payload`` must be the raw request body, byte for byte; re-serialized
    JSON will not verify. ``secrets`` holds every currently active signing
    secret, so deliveries keep verifying while a secret is being rotated.
    """
    if tolerance <= 0:
        raise ValueError("tolerance must be positive; zero would disable the replay check")
    if not secrets:
        raise ValueError("at least one signing secret is required")
    timestamp, signatures = _parse(header)
    signed = f"{timestamp}.".encode() + payload
    expected = [hmac.new(secret, signed, hashlib.sha256).hexdigest().encode() for secret in secrets]
    if not any(hmac.compare_digest(e, s) for e in expected for s in signatures):
        raise SignatureError("no valid signature")
    if abs(now - timestamp) > tolerance:
        raise SignatureError("signature timestamp outside the tolerance window")
    return timestamp


class EventInbox:
    """Remembers processed event IDs so a redelivered event has no second effect.

    A real inbox is a table with a unique event ID, written in the same
    transaction as the effect (or as the job that will apply it), and kept at
    least as long as the provider may redeliver.
    """

    def __init__(self) -> None:
        self._seen: set[str] = set()

    def first_delivery(self, event_id: str) -> bool:
        if not event_id:
            raise ValueError("event ID is required")
        if event_id in self._seen:
            return False
        self._seen.add(event_id)
        return True
