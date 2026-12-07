"""An append-only, double-entry ledger.

Every entry moves money between accounts and must balance in each currency:
debits (positive amounts) equal credits (negative amounts). Entries are never
edited or deleted; a mistake is corrected by posting a reversing entry, so the
history of what was believed and when stays intact.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from paylab.money import Money


class LedgerError(ValueError):
    """Base class for ledger errors."""


class UnbalancedEntry(LedgerError):
    """Debits and credits of an entry differ in at least one currency."""


class EntryConflict(LedgerError):
    """An entry ID was reused for different postings."""


@dataclass(frozen=True, slots=True)
class Posting:
    """One line of an entry. Positive amounts are debits, negative are credits."""

    account: str
    amount: Money


def debit(account: str, amount: Money) -> Posting:
    if not amount.is_positive:
        raise LedgerError("a debit takes a positive amount")
    return Posting(account, amount)


def credit(account: str, amount: Money) -> Posting:
    if not amount.is_positive:
        raise LedgerError("a credit takes a positive amount")
    return Posting(account, -amount)


@dataclass(frozen=True, slots=True)
class Entry:
    entry_id: str
    description: str
    postings: tuple[Posting, ...]


def check_balanced(entry: Entry) -> None:
    """Raise unless the entry has two or more non-zero postings balancing per currency."""
    if not entry.entry_id:
        raise LedgerError("an entry needs an ID")
    if len(entry.postings) < 2:
        raise UnbalancedEntry("an entry needs at least two postings")
    totals: defaultdict[str, int] = defaultdict(int)
    for posting in entry.postings:
        if posting.amount.minor == 0:
            raise LedgerError(f"zero posting to {posting.account}")
        totals[posting.amount.currency] += posting.amount.minor
    unbalanced = {currency: total for currency, total in totals.items() if total != 0}
    if unbalanced:
        raise UnbalancedEntry(f"entry {entry.entry_id} does not balance: {unbalanced}")


class Ledger:
    """In-memory ledger; a real one is a database table with the same rules."""

    def __init__(self) -> None:
        self._entries: dict[str, Entry] = {}

    def post(self, entry: Entry) -> bool:
        """Append an entry. Returns False when the identical entry is already posted.

        Posting the same entry again (a retried job, a redelivered event) is a
        no-op; reusing its ID for different postings is an error.
        """
        check_balanced(entry)
        existing = self._entries.get(entry.entry_id)
        if existing is not None:
            if existing == entry:
                return False
            raise EntryConflict(f"entry {entry.entry_id} already posted with different postings")
        self._entries[entry.entry_id] = entry
        return True

    def reverse(self, entry_id: str, reversal_id: str, description: str) -> Entry:
        """Post the mirror image of an existing entry and return it."""
        try:
            original = self._entries[entry_id]
        except KeyError:
            raise LedgerError(f"no entry {entry_id} to reverse") from None
        reversal = Entry(
            reversal_id,
            description,
            tuple(Posting(p.account, -p.amount) for p in original.postings),
        )
        self.post(reversal)
        return reversal

    def entries(self) -> tuple[Entry, ...]:
        return tuple(self._entries.values())

    def balance(self, account: str, currency: str) -> Money:
        """Debit-positive balance of one account in one currency."""
        total = Money.zero(currency)
        for entry in self._entries.values():
            for posting in entry.postings:
                if posting.account == account and posting.amount.currency == currency:
                    total += posting.amount
        return total

    def trial_balance(self) -> dict[str, Money]:
        """Sum of every posting per currency; zero in every currency for a sound ledger."""
        totals: dict[str, Money] = {}
        for entry in self._entries.values():
            for posting in entry.postings:
                currency = posting.amount.currency
                totals[currency] = totals.get(currency, Money.zero(currency)) + posting.amount
        return totals
