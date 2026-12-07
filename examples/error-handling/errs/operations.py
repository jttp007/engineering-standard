"""Failing safely in the middle of work: permission checks, batches, and transfers.

A permission check that cannot be completed denies (fails closed). A batch
reports which items failed instead of claiming success. A money transfer runs
in one transaction, so a failure part-way leaves no half-done state.
"""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from errs.domain import (
    AppError,
    Conflict,
    DependencyUnavailable,
    FieldError,
    Forbidden,
    NotFound,
    ValidationFailed,
)

log = logging.getLogger("errs.operations")


class PolicyStore(Protocol):
    def allowed(self, user: str, action: str, resource: str) -> object: ...


def require_permission(store: PolicyStore, user: str, action: str, resource: str) -> None:
    try:
        decision = store.allowed(user, action, resource)
    except (ConnectionError, TimeoutError) as error:
        raise DependencyUnavailable("The permission check is unavailable. Try again.") from error
    if decision is not True:  # only an explicit yes allows; None, errors, and junk deny
        raise Forbidden("You do not have permission to do this.")


def require_permission_fail_open(store: PolicyStore, user: str, action: str, resource: str) -> None:
    """The defect OWASP calls failing open: when the check breaks, the action is allowed."""
    try:
        decision = store.allowed(user, action, resource)
    except Exception:
        return
    if decision is False:
        raise Forbidden("You do not have permission to do this.")


class Outcome(StrEnum):
    COMPLETE = "complete"
    PARTIAL = "partial"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class ItemFailure:
    index: int
    code: str
    detail: str


@dataclass(frozen=True, slots=True)
class BatchResult:
    succeeded: tuple[int, ...]
    failed: tuple[ItemFailure, ...]

    @property
    def outcome(self) -> Outcome:
        if not self.failed:
            return Outcome.COMPLETE
        return Outcome.PARTIAL if self.succeeded else Outcome.FAILED


def apply_each[T](items: Iterable[T], operation: Callable[[T], None]) -> BatchResult:
    succeeded: list[int] = []
    failed: list[ItemFailure] = []
    for index, item in enumerate(items):
        try:
            operation(item)
        except AppError as error:
            failed.append(ItemFailure(index, error.code, error.detail))
        except Exception:
            log.exception("batch item %d failed unexpectedly", index)
            failed.append(ItemFailure(index, "INTERNAL", "The item was not processed."))
        else:
            succeeded.append(index)
    return BatchResult(tuple(succeeded), tuple(failed))


Journal = Callable[[str, str, int], None]


def _check_amount(amount: int) -> None:
    if amount <= 0:
        raise ValidationFailed([FieldError("/amount", "Must be greater than zero.")])


def _debit(db: sqlite3.Connection, source: str, amount: int) -> None:
    cursor = db.execute(
        "UPDATE accounts SET balance = balance - ? WHERE id = ? AND balance >= ?",
        (amount, source, amount),
    )
    if cursor.rowcount != 1:
        raise Conflict("The source account does not exist or has insufficient funds.")


def _credit(db: sqlite3.Connection, target: str, amount: int) -> None:
    cursor = db.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (amount, target))
    if cursor.rowcount != 1:
        raise NotFound("The target account does not exist.")


def transfer(
    db: sqlite3.Connection, source: str, target: str, amount: int, journal: Journal
) -> None:
    _check_amount(amount)
    with db:  # one transaction: commits if every step succeeds, rolls back on any error
        _debit(db, source, amount)
        _credit(db, target, amount)
        journal(source, target, amount)


def transfer_step_by_step(
    db: sqlite3.Connection, source: str, target: str, amount: int, journal: Journal
) -> None:
    """The defect: each step commits on its own, so a later failure strands earlier steps."""
    _check_amount(amount)
    _debit(db, source, amount)
    db.commit()
    _credit(db, target, amount)
    db.commit()
    journal(source, target, amount)
