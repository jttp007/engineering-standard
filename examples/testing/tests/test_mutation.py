import sys
from pathlib import Path

import pytest

from qa.mutation import Mutation, Outcome, run, score

SHOP = Path(__file__).parent / "fixtures" / "shop"
MUTATIONS = [
    Mutation("discount.py", "if total_cents >= 10_000:", "if total_cents > 10_000:", "boundary"),
    Mutation("discount.py", "return total_cents // 10", "return total_cents // 5", "rate"),
    Mutation(
        "discount.py",
        '    if total_cents < 0:\n        raise ValueError("negative total")\n',
        "",
        "negative check",
    ),
]


def pytest_command(test_file: str) -> list[str]:
    return [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", test_file]


def outcomes(test_file: str) -> dict[str, Outcome]:
    results = run(SHOP, MUTATIONS, pytest_command(test_file))
    return {r.mutation.label: r.outcome for r in results}


def test_the_fixture_tests_pass_without_mutations() -> None:
    nothing = [Mutation("discount.py", "return 0", "return 0", "no-op")]
    for suite in ("check_weak.py", "check_strong.py"):
        assert run(SHOP, nothing, pytest_command(suite))[0].outcome is Outcome.SURVIVED


def test_weak_tests_miss_the_boundary_and_the_validation() -> None:
    assert outcomes("check_weak.py") == {
        "boundary": Outcome.SURVIVED,
        "rate": Outcome.CAUGHT,
        "negative check": Outcome.SURVIVED,
    }


def test_strong_tests_catch_every_mutation() -> None:
    assert set(outcomes("check_strong.py").values()) == {Outcome.CAUGHT}


def test_score_counts_only_valid_mutations() -> None:
    planted = [
        *MUTATIONS,
        Mutation("discount.py", "not in the file", "x", "typo"),
        Mutation("discount.py", "total_cents", "x", "ambiguous"),  # appears several times
    ]
    results = run(SHOP, planted, pytest_command("check_weak.py"))
    assert [r.outcome for r in results[-2:]] == [Outcome.INVALID, Outcome.INVALID]
    assert score(results) == pytest.approx(1 / 3)
    with pytest.raises(ValueError, match="no valid mutations"):
        score(results[-2:])


def test_a_mutation_that_hangs_the_tests_counts_as_caught() -> None:
    hang = Mutation("discount.py", "    return 0\n", "    while True:\n        pass\n", "hang")
    results = run(SHOP, [hang], pytest_command("check_weak.py"), timeout=5)
    assert results[0].outcome is Outcome.CAUGHT


def test_the_project_itself_is_never_modified() -> None:
    before = (SHOP / "discount.py").read_text(encoding="utf-8")
    run(SHOP, MUTATIONS, pytest_command("check_weak.py"))
    assert (SHOP / "discount.py").read_text(encoding="utf-8") == before
