"""The lifecycle of one card-style payment as a guarded state machine.

The provider is the source of truth for what happened to the money. Its
events can arrive late, twice, or out of order, so applying an event never
moves a payment backwards and never repeats an effect.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from paylab.money import Money


class Status(StrEnum):
    CREATED = "created"
    REQUIRES_ACTION = "requires_action"  # for example a 3-D Secure challenge
    AUTHORIZED = "authorized"
    CAPTURED = "captured"
    CANCELED = "canceled"  # released before capture
    FAILED = "failed"


TERMINAL = frozenset({Status.CAPTURED, Status.CANCELED, Status.FAILED})
_RANK = {
    Status.CREATED: 0,
    Status.REQUIRES_ACTION: 1,
    Status.AUTHORIZED: 2,
    Status.CAPTURED: 3,
    Status.CANCELED: 3,
    Status.FAILED: 3,
}


class PaymentError(ValueError):
    """Base class for payment errors."""


class InvalidTransition(PaymentError):
    """The requested step is not allowed from the current status."""


class RefundConflict(PaymentError):
    """A refund ID was reused with a different amount."""


class RefundExceedsCapture(PaymentError):
    """Refunds would return more than was captured."""


@dataclass(frozen=True, slots=True)
class Refund:
    refund_id: str
    amount: Money


class Payment:
    def __init__(self, payment_id: str, amount: Money) -> None:
        if not amount.is_positive:
            raise PaymentError("a payment amount must be positive")
        self.payment_id = payment_id
        self.amount = amount
        self.status = Status.CREATED
        self.authorized = Money.zero(amount.currency)
        self.captured = Money.zero(amount.currency)
        self.failure_reason: str | None = None
        self._refunds: dict[str, Refund] = {}

    def _require(self, *allowed: Status) -> None:
        if self.status not in allowed:
            raise InvalidTransition(f"{self.payment_id} is {self.status}")

    def require_action(self) -> None:
        self._require(Status.CREATED)
        self.status = Status.REQUIRES_ACTION

    def authorize(self, amount: Money | None = None) -> None:
        """Record an authorization; a partial authorization may be less than requested."""
        self._require(Status.CREATED, Status.REQUIRES_ACTION)
        approved = self.amount if amount is None else amount
        if not approved.is_positive or approved > self.amount:
            raise PaymentError("authorized amount must be positive and within the request")
        self.authorized = approved
        self.status = Status.AUTHORIZED

    def capture(self, amount: Money | None = None) -> None:
        """Capture once, up to the authorized amount; any remainder is released."""
        self._require(Status.AUTHORIZED)
        captured = self.authorized if amount is None else amount
        if not captured.is_positive or captured > self.authorized:
            raise PaymentError("captured amount must be positive and within the authorization")
        self.captured = captured
        self.status = Status.CAPTURED

    def cancel(self) -> None:
        self._require(Status.CREATED, Status.REQUIRES_ACTION, Status.AUTHORIZED)
        self.status = Status.CANCELED

    def fail(self, reason: str) -> None:
        self._require(Status.CREATED, Status.REQUIRES_ACTION, Status.AUTHORIZED)
        self.failure_reason = reason
        self.status = Status.FAILED

    @property
    def refunded(self) -> Money:
        total = Money.zero(self.amount.currency)
        for refund in self._refunds.values():
            total += refund.amount
        return total

    @property
    def refundable(self) -> Money:
        return self.captured - self.refunded

    def refund(self, refund_id: str, amount: Money) -> Refund:
        """Refund part or all of the capture; the same refund ID never refunds twice."""
        existing = self._refunds.get(refund_id)
        if existing is not None:
            if existing.amount != amount:
                raise RefundConflict(f"refund {refund_id} already exists for {existing.amount}")
            return existing
        self._require(Status.CAPTURED)
        if not amount.is_positive:
            raise PaymentError("a refund amount must be positive")
        if amount > self.refundable:
            raise RefundExceedsCapture(
                f"refund of {amount} exceeds the refundable {self.refundable}"
            )
        refund = Refund(refund_id, amount)
        self._refunds[refund_id] = refund
        return refund

    def apply_event(self, status: Status, amount: Money | None = None) -> bool:
        """Apply a provider event. Returns False when it is a duplicate or arrived late.

        Two different final states (for example captured, then failed) cannot
        both be true; that raises so a person investigates instead of the code
        guessing.
        """
        if status is self.status:
            return False
        if self.status in TERMINAL:
            if status in TERMINAL:
                raise InvalidTransition(
                    f"{self.payment_id} is {self.status}; provider reports {status}"
                )
            return False
        if _RANK[status] < _RANK[self.status]:
            return False
        if status is Status.REQUIRES_ACTION:
            self.require_action()
        elif status is Status.AUTHORIZED:
            self.authorize(amount)
        elif status is Status.CAPTURED:
            # Missed the authorization event: the capture implies it.
            if self.status is not Status.AUTHORIZED:
                self.authorize(amount)
            self.capture(amount)
        elif status is Status.CANCELED:
            self.cancel()
        elif status is Status.FAILED:
            self.fail("reported by provider")
        return True
