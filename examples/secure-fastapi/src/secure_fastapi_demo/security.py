"""Authentication primitives that are intentionally small and explicit."""

from __future__ import annotations

import hashlib
import secrets
import threading
import time
from collections import OrderedDict, deque

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

PASSWORD_HASHER = PasswordHasher(
    type=Type.ID,
    time_cost=2,
    memory_cost=19_456,
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


def hash_password(password: str) -> str:
    return PASSWORD_HASHER.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return PASSWORD_HASHER.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def issue_session_token() -> str:
    """Generate an opaque 256-bit bearer value; callers must persist only its digest."""
    return secrets.token_urlsafe(32)


def digest_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("ascii")).hexdigest()


class LoginRateLimiter:
    """Bounded per-process failed and successful login-attempt limiter for this local demo."""

    def __init__(self, max_attempts: int = 5, window_seconds: int = 60, max_clients: int = 1024):
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self.max_clients = max_clients
        self._attempts: OrderedDict[str, deque[float]] = OrderedDict()
        self._lock = threading.Lock()

    def allow(self, client_key: str) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            for key in list(self._attempts):
                timestamps = self._attempts[key]
                while timestamps and timestamps[0] <= cutoff:
                    timestamps.popleft()
                if not timestamps:
                    del self._attempts[key]

            timestamps = self._attempts.get(client_key)
            if timestamps is None:
                if len(self._attempts) >= self.max_clients:
                    self._attempts.popitem(last=False)
                timestamps = deque()
                self._attempts[client_key] = timestamps
            self._attempts.move_to_end(client_key)

            if len(timestamps) >= self.max_attempts:
                return False
            timestamps.append(now)
            return True
