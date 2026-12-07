from __future__ import annotations

from decimal import Decimal

import pytest

from langdemo.quantity import parse_money, parse_quantity
from langdemo.subprocess_safe import run


@pytest.mark.parametrize("bad", [True, False, 0, -1, 1.0, "1", None])
def test_quantity_rejects_non_positive_integers_and_bool(bad: object) -> None:
    with pytest.raises(ValueError, match="positive integer"):
        parse_quantity(bad)


def test_quantity_accepts_a_positive_integer() -> None:
    assert parse_quantity(3) == 3


def test_float_money_is_wrong_and_decimal_is_exact() -> None:
    assert 0.1 + 0.2 != 0.3
    assert parse_money("0.10") + parse_money("0.20") == Decimal("0.30")


@pytest.mark.parametrize("bad", ["NaN", "Infinity", "1.001", "abc", ""])
def test_money_rejects_invalid_amounts(bad: str) -> None:
    with pytest.raises(ValueError, match="amount"):
        parse_money(bad)


def test_shell_metacharacters_stay_data_when_no_shell_is_used() -> None:
    hostile = "x; echo INJECTED && true"
    assert run(["/bin/echo", hostile]).strip() == hostile


def test_a_timeout_stops_a_runaway_process() -> None:
    import subprocess

    with pytest.raises(subprocess.TimeoutExpired):
        run(["/bin/sleep", "5"], timeout=0.2)
