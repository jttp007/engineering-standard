from dataclasses import replace
from datetime import date

import pytest

from qa.flaky import Quarantine, Run, flake_rates, gate, policy_problems

TODAY = date(2026, 12, 7)


def runs(test: str, commit: str, *outcomes: bool) -> list[Run]:
    return [Run(test, commit, passed) for passed in outcomes]


def test_only_tests_that_pass_and_fail_on_the_same_commit_are_flaky() -> None:
    history = [
        *runs("test_stable", "c1", True, True),
        *runs("test_timing", "c1", True, False, True),
        *runs("test_timing", "c2", True, True),
        *runs("test_broken", "c2", False, False),  # always fails: broken, not flaky
        *runs("test_regressed", "c1", True),
        *runs("test_regressed", "c2", False),  # a change broke it: not flaky
    ]
    assert flake_rates(history) == {"test_timing": pytest.approx(1 / 5)}


BASE = Quarantine(
    test="test_timing",
    owner="payments-team",
    issue="QA-123",
    added=date(2026, 12, 1),
    expires=date(2026, 12, 21),
)


def test_a_complete_quarantine_passes_the_policy() -> None:
    assert policy_problems([BASE], TODAY) == []


@pytest.mark.parametrize(
    ("quarantine", "problem"),
    [
        (replace(BASE, owner=" "), "no owner"),
        (replace(BASE, issue=""), "no tracking issue"),
        (replace(BASE, expires=date(2027, 1, 15)), "longer than 30 days"),
        (
            replace(BASE, added=date(2026, 11, 1), expires=date(2026, 12, 1)),
            "expired on 2026-12-01",
        ),
    ],
)
def test_quarantines_need_an_owner_an_issue_and_a_near_expiry(
    quarantine: Quarantine, problem: str
) -> None:
    problems = policy_problems([quarantine], TODAY)
    assert len(problems) == 1
    assert problem in problems[0]


def test_quarantined_failures_are_reported_but_do_not_block() -> None:
    result = gate({"test_timing": False, "test_ok": True}, [BASE], TODAY)
    assert result.passed
    assert result.quarantined == ("test_timing",)


def test_other_failures_block() -> None:
    result = gate({"test_timing": False, "test_login": False}, [BASE], TODAY)
    assert not result.passed
    assert result.blocking == ("test_login",)


def test_an_expired_or_ownerless_quarantine_blocks_again() -> None:
    expired = replace(BASE, added=date(2026, 11, 1), expires=date(2026, 12, 1))
    assert gate({"test_timing": False}, [expired], TODAY).blocking == ("test_timing",)
    ownerless = replace(BASE, owner="")
    assert gate({"test_timing": False}, [ownerless], TODAY).blocking == ("test_timing",)
    last_day = replace(BASE, expires=TODAY)
    assert gate({"test_timing": False}, [last_day], TODAY).passed


def test_a_quarantine_is_valid_through_its_last_day() -> None:
    assert policy_problems([replace(BASE, expires=TODAY)], TODAY) == []
