import sqlite3
from collections.abc import Callable, Iterator

import pytest

from errs.domain import (
    Conflict,
    DependencyUnavailable,
    Forbidden,
    NotFound,
    ValidationFailed,
)
from errs.operations import (
    Outcome,
    apply_each,
    require_permission,
    require_permission_fail_open,
    transfer,
    transfer_step_by_step,
)


class Store:
    def __init__(self, answer: object = None, error: Exception | None = None) -> None:
        self.answer = answer
        self.error = error

    def allowed(self, user: str, action: str, resource: str) -> object:
        if self.error is not None:
            raise self.error
        return self.answer


def test_an_explicit_yes_allows() -> None:
    require_permission(Store(True), "ana", "refund", "order/42")


@pytest.mark.parametrize("answer", [False, None, "yes", 1, {}])
def test_anything_but_an_explicit_yes_denies(answer: object) -> None:
    with pytest.raises(Forbidden):
        require_permission(Store(answer), "ana", "refund", "order/42")


def test_an_unavailable_policy_store_denies_with_a_retryable_error() -> None:
    outage = ConnectionError("policy service refused connection")
    with pytest.raises(DependencyUnavailable) as caught:
        require_permission(Store(error=outage), "ana", "refund", "order/42")
    assert caught.value.__cause__ is outage


def test_a_bug_in_the_policy_store_is_not_an_approval() -> None:
    with pytest.raises(KeyError):
        require_permission(Store(error=KeyError("role")), "ana", "refund", "order/42")


def test_the_fail_open_version_allows_when_the_check_breaks() -> None:
    require_permission_fail_open(Store(error=ConnectionError()), "ana", "refund", "order/42")
    require_permission_fail_open(Store(None), "ana", "refund", "order/42")


def ship(item: str) -> None:
    if item == "missing":
        raise NotFound("No such order.")
    if item == "broken":
        raise RuntimeError("serializer crashed on token=abc123")


def test_a_batch_where_everything_works_is_complete() -> None:
    result = apply_each(["a", "b"], ship)
    assert result.outcome is Outcome.COMPLETE
    assert result.succeeded == (0, 1)


def test_partial_failure_is_reported_per_item(caplog: pytest.LogCaptureFixture) -> None:
    result = apply_each(["a", "missing", "b", "broken"], ship)
    assert result.outcome is Outcome.PARTIAL
    assert result.succeeded == (0, 2)
    assert [(f.index, f.code) for f in result.failed] == [(1, "NOT_FOUND"), (3, "INTERNAL")]
    assert "abc123" not in result.failed[1].detail  # the defect's text stays in the log
    assert [r.levelname for r in caplog.records] == ["ERROR"]


def test_a_batch_where_nothing_works_has_failed() -> None:
    assert apply_each(["missing", "broken"], ship).outcome is Outcome.FAILED


Transfer = Callable[[sqlite3.Connection, str, str, int, Callable[[str, str, int], None]], None]


@pytest.fixture
def db() -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(":memory:")
    connection.execute("CREATE TABLE accounts (id TEXT PRIMARY KEY, balance INTEGER NOT NULL)")
    connection.executemany("INSERT INTO accounts VALUES (?, ?)", [("ana", 100), ("ben", 0)])
    connection.commit()
    yield connection
    connection.close()


def balances(db: sqlite3.Connection) -> dict[str, int]:
    return dict(db.execute("SELECT id, balance FROM accounts ORDER BY id").fetchall())


def journal(entries: list[tuple[str, str, int]]) -> Callable[[str, str, int], None]:
    return lambda source, target, amount: entries.append((source, target, amount))


def broken_journal(source: str, target: str, amount: int) -> None:
    raise OSError("journal disk full")


def test_a_transfer_moves_money_and_records_it(db: sqlite3.Connection) -> None:
    entries: list[tuple[str, str, int]] = []
    transfer(db, "ana", "ben", 30, journal(entries))
    assert balances(db) == {"ana": 70, "ben": 30}
    assert entries == [("ana", "ben", 30)]


@pytest.mark.parametrize(
    ("target", "amount", "journal_step", "error"),
    [
        ("nobody", 30, None, NotFound),  # fails after the debit
        ("ben", 30, broken_journal, OSError),  # fails after the debit and the credit
        ("ben", 500, None, Conflict),  # insufficient funds
        ("ben", 0, None, ValidationFailed),
    ],
)
def test_a_failed_transfer_changes_nothing(
    db: sqlite3.Connection,
    target: str,
    amount: int,
    journal_step: Callable[[str, str, int], None] | None,
    error: type[Exception],
) -> None:
    with pytest.raises(error):
        transfer(db, "ana", target, amount, journal_step or journal([]))
    assert balances(db) == {"ana": 100, "ben": 0}


def test_committing_step_by_step_loses_money_on_a_late_failure(db: sqlite3.Connection) -> None:
    with pytest.raises(NotFound):
        transfer_step_by_step(db, "ana", "nobody", 30, journal([]))
    assert balances(db) == {"ana": 70, "ben": 0}  # 30 debited and never credited
