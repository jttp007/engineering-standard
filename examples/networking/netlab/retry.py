"""Bounded retries: exponential backoff with full jitter, a retry budget, and a deadline.

Retry only when it is safe and useful:

* the method is idempotent (RFC 9110 section 9.2.2), or the request carries an idempotency key
  that the server uses to deduplicate, or the request was never sent (connection refused);
* the failure is transient (connection refused or reset, 429, 502, 503, 504);
* the retry budget has tokens, so retries cannot multiply load during an outage;
* the deadline leaves time for the wait and another attempt.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass

from .timeouts import Deadline, DeadlineExceeded, Response

IDEMPOTENT_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE", "PUT", "DELETE"})
RETRYABLE_STATUSES = frozenset({429, 502, 503, 504})


@dataclass(frozen=True)
class Backoff:
    base: float = 0.1
    cap: float = 5.0

    def delay(self, retry: int, rng: random.Random) -> float:
        """Full jitter: uniform between 0 and the exponential bound, so clients spread out."""
        return rng.uniform(0, min(self.cap, self.base * 2**retry))


class RetryBudget:
    """Token bucket: each request earns ``ratio`` tokens and each retry spends one.

    With ``ratio=0.1``, retries add at most about 10% to the load once the initial reserve is
    spent, however long the outage lasts. A per-request attempt limit alone cannot do that.
    """

    def __init__(self, ratio: float = 0.1, reserve: float = 10.0) -> None:
        self.ratio = ratio
        self.capacity = reserve
        self.tokens = reserve

    def record_request(self) -> None:
        self.tokens = min(self.capacity, self.tokens + self.ratio)

    def try_spend(self) -> bool:
        if self.tokens >= 1:
            self.tokens -= 1
            return True
        return False


def retry_after_seconds(response: Response) -> float | None:
    value = response.headers.get("Retry-After")
    if value is None:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        return None  # an HTTP date; a real client would parse it too


def safe_to_retry(method: str, headers: dict[str, str], *, request_was_sent: bool) -> bool:
    if not request_was_sent:
        return True
    return method.upper() in IDEMPOTENT_METHODS or "Idempotency-Key" in headers


def call_with_retries(
    send: Callable[[], Response],
    *,
    method: str,
    headers: dict[str, str],
    deadline: Deadline,
    max_attempts: int = 3,
    backoff: Backoff | None = None,
    budget: RetryBudget | None = None,
    sleep: Callable[[float], None],
    rng: random.Random,
) -> Response:
    """Call ``send`` until it succeeds, a stop condition is met, or attempts run out.

    The last response is returned, or the last connection error is raised, so the caller sees
    the real failure rather than a generic "retries exhausted".
    """
    backoff = backoff or Backoff()
    budget = budget or RetryBudget()
    budget.record_request()
    attempt = 1
    while True:
        response: Response | None = None
        error: OSError | None = None
        wait_at_least = 0.0
        try:
            response = send()
        except DeadlineExceeded:
            raise
        except ConnectionRefusedError as refused:
            # Nothing reached the server, so even a POST can be sent again.
            error = refused
        except (ConnectionResetError, TimeoutError) as failed:
            # The server may have acted before the connection failed: only safe requests repeat.
            if not safe_to_retry(method, headers, request_was_sent=True):
                raise
            error = failed
        else:
            if (
                response.status not in RETRYABLE_STATUSES
                or not safe_to_retry(method, headers, request_was_sent=True)
                or attempt >= max_attempts
            ):
                return response
            wait_at_least = retry_after_seconds(response) or 0.0

        delay = max(wait_at_least, backoff.delay(attempt - 1, rng))
        if attempt >= max_attempts or delay >= deadline.remaining() or not budget.try_spend():
            # Out of attempts, out of time for the wait, or out of budget: report the last result.
            if response is not None:
                return response
            if error is None:  # unreachable: one of response or error is always set
                raise RuntimeError("no response and no error")
            raise error
        sleep(delay)
        attempt += 1
