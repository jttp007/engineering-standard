"""Idempotency keys for operations that move money.

A client sends a unique key with a request it may retry. The server stores
the key with a fingerprint of the request, then the result. A retry with the
same key and request gets the stored result; the same key with a different
request is refused; a retry while the first attempt still runs is told to
wait. Status codes follow the IETF Idempotency-Key draft (400, 409, 422).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

MAX_KEY_LENGTH = 255
MISSING_KEY_STATUS = 400


class Outcome(StrEnum):
    PROCEED = "proceed"  # first time: run the operation
    REPLAY = "replay"  # finished before: return the stored result
    IN_PROGRESS = "in_progress"  # still running: HTTP 409, retry later
    MISMATCH = "mismatch"  # key reused for another request: HTTP 422


HTTP_STATUS = {Outcome.IN_PROGRESS: 409, Outcome.MISMATCH: 422}


class IdempotencyKeyError(ValueError):
    """The key is missing or malformed (HTTP 400)."""


def validate_key(key: str | None) -> str:
    if not key:
        raise IdempotencyKeyError("Idempotency-Key is required for this operation")
    if len(key) > MAX_KEY_LENGTH or not key.isascii() or not key.isprintable() or " " in key:
        raise IdempotencyKeyError("Idempotency-Key must be 1-255 printable ASCII characters")
    return key


def fingerprint(method: str, path: str, body: Mapping[str, object]) -> str:
    """Hash a canonical form of the request so key reuse with other data is caught."""
    canonical = json.dumps(
        {"method": method.upper(), "path": path, "body": body},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(slots=True)
class _Record[R]:
    fingerprint: str
    created_at: float
    result: R | None = None
    done: bool = False


@dataclass(frozen=True, slots=True)
class Decision[R]:
    outcome: Outcome
    result: R | None = None


class IdempotencyStore[R]:
    """In-memory store. A real one is a table whose unique key is (principal, key),
    written in the same transaction as the operation's effect."""

    def __init__(self, ttl_seconds: float = 86_400) -> None:
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        self.ttl_seconds = ttl_seconds
        self._records: dict[tuple[str, str], _Record[R]] = {}

    def _expire(self, now: float) -> None:
        expired = [k for k, r in self._records.items() if now - r.created_at >= self.ttl_seconds]
        for scoped in expired:
            del self._records[scoped]

    def begin(self, principal: str, key: str, request_fingerprint: str, now: float) -> Decision[R]:
        """Claim the key for this principal, or say what to do with the retry."""
        self._expire(now)
        scoped = (principal, validate_key(key))
        record = self._records.get(scoped)
        if record is None:
            self._records[scoped] = _Record(request_fingerprint, now)
            return Decision(Outcome.PROCEED)
        if record.fingerprint != request_fingerprint:
            return Decision(Outcome.MISMATCH)
        if not record.done:
            return Decision(Outcome.IN_PROGRESS)
        return Decision(Outcome.REPLAY, record.result)

    def complete(self, principal: str, key: str, result: R) -> None:
        """Store the result of an operation that ran (including a business decline)."""
        record = self._records.get((principal, key))
        if record is None or record.done:
            raise KeyError(f"no running operation for key {key!r}")
        record.result = result
        record.done = True

    def release(self, principal: str, key: str) -> None:
        """Forget a claim whose operation provably had no effect (for example it
        failed validation), so the client may retry with the same key."""
        record = self._records.get((principal, key))
        if record is None or record.done:
            raise KeyError(f"no running operation for key {key!r}")
        del self._records[(principal, key)]
