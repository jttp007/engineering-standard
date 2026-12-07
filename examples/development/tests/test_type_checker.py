"""What the type checker proves, and what it cannot.

Each snippet is checked by mypy in strict mode, in one run. The first group
must fail with a specific error; the second must pass, either because it is
correct or because an escape hatch hides a real bug that only a runtime check
catches (see test_domain.py).
"""

from __future__ import annotations

import textwrap
from pathlib import Path

import mypy.api
import pytest

ROOT = Path(__file__).resolve().parents[1]

SNIPPETS: dict[str, str] = {
    "snippet_mixed_ids": """
        from dev.domain import OrderId, UserId

        def cancel(order_id: OrderId) -> None: ...

        cancel(UserId("usr_abcd1234"))
    """,
    "snippet_missing_case": """
        import enum
        from typing import assert_never

        class Status(enum.Enum):
            PENDING = "pending"
            PAID = "paid"
            REFUNDED = "refunded"  # added later; the match below was not updated

        def next_action(status: Status) -> str:
            match status:
                case Status.PENDING:
                    return "collect payment"
                case Status.PAID:
                    return "ship"
                case _:
                    assert_never(status)
    """,
    "snippet_unchecked_none": """
        def find(name: str) -> str | None:
            return None

        def shout(name: str) -> str:
            return find(name).upper()
    """,
    "snippet_bad_currency": """
        from dev.domain import Money

        Money(100, "GBP")
    """,
    "snippet_read_only": """
        from dev.domain import Money

        Money(100, "USD").cents = 1
    """,
    "snippet_wrong_arguments": """
        from dev.refactor import Shadow, shipping_cost, shipping_cost_v2

        shadow = Shadow(shipping_cost, shipping_cost_v2)
        shadow(1.0, "PA")
    """,
    "snippet_correct": """
        from dev.domain import Money, OrderId, Status, next_action

        def find(name: str) -> str | None:
            return None

        def shout(name: str) -> str:
            found = find(name)
            return "" if found is None else found.upper()

        def cancel(order_id: OrderId) -> str:
            return next_action(Status.CANCELLED)

        total = Money(100, "USD") + Money(250, "USD")
        cancel(OrderId("ord_abcd1234"))
    """,
    "snippet_escape_hatches": """
        from typing import Any, TypeGuard, cast

        from dev.domain import Money

        def is_int(value: object) -> TypeGuard[int]:
            return isinstance(value, str)  # wrong, and the checker trusts it

        def from_json(raw: Any) -> Money:
            return Money(raw["cents"], raw["currency"])  # Any turns checking off

        Money(cast(int, "100"), "USD")  # cast() is an unchecked claim
        Money(100, "GBP")  # type: ignore[arg-type]
    """,
}


@pytest.fixture(scope="module")
def errors(tmp_path_factory: pytest.TempPathFactory) -> dict[str, list[str]]:
    work = tmp_path_factory.mktemp("snippets")
    for name, code in SNIPPETS.items():
        (work / f"{name}.py").write_text(textwrap.dedent(code))
    config = work / "mypy.ini"
    config.write_text(f"[mypy]\nstrict = True\nmypy_path = {ROOT}\n")
    stdout, stderr, _status = mypy.api.run(
        [
            "--config-file",
            str(config),
            "--cache-dir",
            str(work / ".mypy_cache"),
            "--no-error-summary",
            "--no-pretty",
            *(str(work / f"{name}.py") for name in SNIPPETS),
        ]
    )
    assert stderr == ""
    found: dict[str, list[str]] = {name: [] for name in SNIPPETS}
    for line in stdout.splitlines():
        path, _, rest = line.partition(":")
        if ": error: " in rest:
            found[Path(path).stem].append(rest.split(": error: ", 1)[1])
    return found


@pytest.mark.parametrize(
    ("name", "code", "fragment"),
    [
        ("snippet_mixed_ids", "arg-type", 'type "UserId"; expected "OrderId"'),
        ("snippet_missing_case", "arg-type", "Literal[Status.REFUNDED]"),
        ("snippet_unchecked_none", "union-attr", 'Item "None" of "str | None"'),
        ("snippet_bad_currency", "arg-type", "\"Literal['GBP']\""),
        ("snippet_read_only", "misc", "read-only"),
        ("snippet_wrong_arguments", "call-arg", 'Missing positional argument "express"'),
    ],
)
def test_checker_rejects(errors: dict[str, list[str]], name: str, code: str, fragment: str) -> None:
    assert len(errors[name]) == 1, errors[name]
    assert errors[name][0].endswith(f"[{code}]")
    assert fragment in errors[name][0]


def test_correct_code_passes(errors: dict[str, list[str]]) -> None:
    assert errors["snippet_correct"] == []


def test_escape_hatches_pass_the_checker_while_hiding_bugs(errors: dict[str, list[str]]) -> None:
    assert errors["snippet_escape_hatches"] == []
