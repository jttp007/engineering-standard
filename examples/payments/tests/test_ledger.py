import pytest

from paylab.ledger import (
    Entry,
    EntryConflict,
    Ledger,
    LedgerError,
    Posting,
    UnbalancedEntry,
    credit,
    debit,
)
from paylab.money import Money


def usd(text: str) -> Money:
    return Money.parse(text, "USD")


def capture_entry(entry_id: str = "cap-1") -> Entry:
    return Entry(
        entry_id,
        "capture order 1001",
        (debit("processor_receivable", usd("100.00")), credit("sales", usd("100.00"))),
    )


def test_balanced_entry_posts_and_updates_balances() -> None:
    ledger = Ledger()
    assert ledger.post(capture_entry())
    assert ledger.balance("processor_receivable", "USD") == usd("100.00")
    assert ledger.balance("sales", "USD") == usd("-100.00")


def test_unbalanced_entry_is_refused() -> None:
    entry = Entry(
        "bad-1",
        "typo",
        (debit("processor_receivable", usd("100.00")), credit("sales", usd("10.00"))),
    )
    with pytest.raises(UnbalancedEntry):
        Ledger().post(entry)


def test_entry_must_balance_in_each_currency_separately() -> None:
    entry = Entry(
        "fx-1",
        "mixing currencies is not a conversion",
        (debit("cash_usd", usd("100.00")), credit("cash_pab", Money.parse("100.00", "PAB"))),
    )
    with pytest.raises(UnbalancedEntry):
        Ledger().post(entry)


def test_single_posting_and_zero_postings_are_refused() -> None:
    with pytest.raises(UnbalancedEntry):
        Ledger().post(Entry("one", "x", (debit("cash", usd("1.00")),)))
    with pytest.raises(LedgerError):
        Ledger().post(Entry("zero", "x", (Posting("a", usd("0.00")), Posting("b", usd("0.00")))))
    with pytest.raises(LedgerError):
        debit("cash", usd("-1.00"))


def test_reposting_the_same_entry_is_a_no_op() -> None:
    ledger = Ledger()
    assert ledger.post(capture_entry())
    assert not ledger.post(capture_entry())
    assert ledger.balance("sales", "USD") == usd("-100.00")


def test_reusing_an_entry_id_for_other_postings_is_a_conflict() -> None:
    ledger = Ledger()
    ledger.post(capture_entry())
    other = Entry(
        "cap-1",
        "capture order 1001",
        (debit("processor_receivable", usd("90.00")), credit("sales", usd("90.00"))),
    )
    with pytest.raises(EntryConflict):
        ledger.post(other)


def test_corrections_are_reversals_not_edits() -> None:
    ledger = Ledger()
    ledger.post(capture_entry())
    ledger.reverse("cap-1", "cap-1-reversal", "captured in error")
    assert ledger.balance("sales", "USD") == usd("0.00")
    assert [entry.entry_id for entry in ledger.entries()] == ["cap-1", "cap-1-reversal"]
    with pytest.raises(LedgerError):
        ledger.reverse("missing", "r", "nothing to reverse")


def test_capture_fee_payout_and_refund_keep_the_books_balanced() -> None:
    ledger = Ledger()
    ledger.post(capture_entry())
    ledger.post(
        Entry(
            "payout-1",
            "provider pays out net of fees",
            (
                debit("bank", usd("96.80")),
                debit("processing_fees", usd("3.20")),
                credit("processor_receivable", usd("100.00")),
            ),
        )
    )
    ledger.post(
        Entry(
            "refund-1",
            "partial refund",
            (debit("refunds", usd("25.00")), credit("processor_receivable", usd("25.00"))),
        )
    )
    assert ledger.balance("bank", "USD") == usd("96.80")
    assert ledger.balance("processor_receivable", "USD") == usd("-25.00")
    assert ledger.trial_balance() == {"USD": usd("0.00")}
