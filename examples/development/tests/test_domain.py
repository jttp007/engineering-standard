from __future__ import annotations

import copy
import dataclasses
from datetime import UTC, datetime
from typing import Any, cast

import pytest

from dev.domain import (
    MAX_PROBLEMS,
    Currency,
    Money,
    Order,
    ParseError,
    Status,
    is_currency,
    next_action,
    parse_order,
    pointer,
)


def valid() -> dict[str, Any]:
    return {
        "id": "ord_a1b2c3d4",
        "customer": "usr_0000abcd",
        "status": "pending",
        "placed_at": "2026-12-07T10:00:00-05:00",
        "note": "leave at the door",
        "lines": [
            {"sku": "MUG-01", "quantity": 2, "unit_price_cents": 1250, "currency": "USD"},
            {"sku": "TEE-XL", "quantity": 1, "unit_price_cents": 1999, "currency": "USD"},
        ],
    }


def problems_for(data: object) -> dict[str, str]:
    with pytest.raises(ParseError) as caught:
        parse_order(data)
    return dict(caught.value.problems)


def with_field(path: tuple[str | int, ...], value: object) -> dict[str, Any]:
    data = valid()
    target: Any = data
    for token in path[:-1]:
        target = target[token]
    target[path[-1]] = value
    return data


def without_field(path: tuple[str | int, ...]) -> dict[str, Any]:
    data = valid()
    target: Any = data
    for token in path[:-1]:
        target = target[token]
    del target[path[-1]]
    return data


# --- A valid order -----------------------------------------------------------


def test_valid_order_parses_into_typed_values() -> None:
    order = parse_order(valid())
    assert isinstance(order, Order)
    assert order.id == "ord_a1b2c3d4"
    assert order.status is Status.PENDING
    assert order.lines[0].unit_price == Money(1250, "USD")
    assert order.total() == Money(2 * 1250 + 1999, "USD")
    assert order.note == "leave at the door"


def test_timestamp_with_an_offset_is_stored_in_utc() -> None:
    order = parse_order(valid())
    assert order.placed_at == datetime(2026, 12, 7, 15, 0, tzinfo=UTC)
    assert order.placed_at.tzinfo is UTC  # equal instants are not enough; the zone is UTC
    assert parse_order(with_field(("placed_at",), "2026-12-07T15:00:00Z")).placed_at == (
        order.placed_at
    )


def test_parsing_does_not_change_the_input() -> None:
    data = valid()
    before = copy.deepcopy(data)
    parse_order(data)
    assert data == before


# --- Shape: objects, required and unknown fields -----------------------------


@pytest.mark.parametrize("data", [None, [], "order", 3, True])
def test_top_level_must_be_an_object(data: object) -> None:
    assert problems_for(data) == {"": "must be an object"}


def test_every_missing_required_field_is_reported() -> None:
    assert problems_for({}) == {
        "/id": "required",
        "/customer": "required",
        "/status": "required",
        "/lines": "required",
        "/placed_at": "required",
    }


def test_missing_line_fields_are_reported_with_their_index() -> None:
    data = valid()
    data["lines"][1] = {"sku": "TEE-XL"}
    assert problems_for(data) == {
        "/lines/1/currency": "required",
        "/lines/1/quantity": "required",
        "/lines/1/unit_price_cents": "required",
    }


def test_unknown_fields_are_rejected_at_every_level() -> None:
    data = valid()
    data["is_admin"] = True
    data["lines"][0]["discount"] = 100
    assert problems_for(data) == {
        "/is_admin": "unknown field",
        "/lines/0/discount": "unknown field",
    }


def test_pointer_escapes_tilde_and_slash() -> None:
    assert pointer("a/b~c", 0) == "/a~1b~0c/0"
    data = valid()
    data["a/b~c"] = 1
    assert problems_for(data) == {"/a~1b~0c": "unknown field"}


def test_note_may_be_absent_or_null() -> None:
    assert parse_order(without_field(("note",))).note is None
    assert parse_order(with_field(("note",), None)).note is None


# --- Strings: exact formats ---------------------------------------------------


@pytest.mark.parametrize(
    ("field", "value", "ok"),
    [
        ("id", "ord_abcd1234", True),
        ("id", "ord_" + "a" * 32, True),
        ("id", "ord_abc1234", False),  # 7 characters
        ("id", "ord_" + "a" * 33, False),
        ("id", "ord_ABCD1234", False),
        ("id", "ord_abcd1234\n", False),  # `$` in re.match would accept this
        ("id", " ord_abcd1234", False),
        ("id", "usr_abcd1234", False),
        ("customer", "usr_abcd1234", True),
        ("customer", "ord_abcd1234", False),
        ("customer", "usr_abcd-234", False),
    ],
)
def test_identifier_formats(field: str, value: str, ok: bool) -> None:
    data = with_field((field,), value)
    if ok:
        assert parse_order(data)
    else:
        assert problems_for(data) == {f"/{field}": "has an invalid format"}


@pytest.mark.parametrize(
    ("value", "ok"),
    [("A", True), ("A" * 32, True), ("A" * 33, False), ("", False), ("mug-01", False)],
)
def test_sku_format(value: str, ok: bool) -> None:
    data = with_field(("lines", 0, "sku"), value)
    if ok:
        assert parse_order(data)
    else:
        assert problems_for(data) == {"/lines/0/sku": "has an invalid format"}


@pytest.mark.parametrize("value", [123, None, ["ord_abcd1234"], {"id": "ord_abcd1234"}])
def test_strings_must_be_strings(value: object) -> None:
    assert problems_for(with_field(("id",), value)) == {"/id": "must be a string"}


@pytest.mark.parametrize("value", ["PENDING", "refunded", "", 1, None])
def test_status_must_be_a_known_value(value: object) -> None:
    assert problems_for(with_field(("status",), value)) == {"/status": "is not a known status"}


def test_note_length_is_bounded() -> None:
    assert parse_order(with_field(("note",), "x" * 500)).note == "x" * 500
    assert problems_for(with_field(("note",), "x" * 501)) == {
        "/note": "must be at most 500 characters"
    }
    assert problems_for(with_field(("note",), 5)) == {"/note": "must be a string or null"}


# --- Numbers: integers only, with bounds -------------------------------------


@pytest.mark.parametrize("value", [True, False, 2.0, "2", None, [2]])
def test_quantity_must_be_a_real_integer(value: object) -> None:
    assert problems_for(with_field(("lines", 0, "quantity"), value)) == {
        "/lines/0/quantity": "must be an integer"
    }


@pytest.mark.parametrize(("value", "ok"), [(0, False), (1, True), (999, True), (1000, False)])
def test_quantity_bounds(value: int, ok: bool) -> None:
    data = with_field(("lines", 0, "quantity"), value)
    if ok:
        assert parse_order(data).lines[0].quantity == value
    else:
        assert problems_for(data) == {"/lines/0/quantity": "must be between 1 and 999"}


@pytest.mark.parametrize(
    ("value", "ok"), [(-1, False), (0, True), (10_000_000, True), (10_000_001, False)]
)
def test_unit_price_bounds(value: int, ok: bool) -> None:
    data = with_field(("lines", 0, "unit_price_cents"), value)
    if ok:
        assert parse_order(data).lines[0].unit_price.cents == value
    else:
        assert problems_for(data) == {"/lines/0/unit_price_cents": "must be between 0 and 10000000"}


# --- Collections -------------------------------------------------------------


def test_lines_count_is_bounded() -> None:
    line = valid()["lines"][0]
    assert len(parse_order(with_field(("lines",), [line] * 100)).lines) == 100
    assert problems_for(with_field(("lines",), [line] * 101)) == {
        "/lines": "must have between 1 and 100 items"
    }
    assert problems_for(with_field(("lines",), [])) == {
        "/lines": "must have between 1 and 100 items"
    }
    assert problems_for(with_field(("lines",), {"0": line})) == {"/lines": "must be an array"}
    assert problems_for(with_field(("lines", 1), "TEE-XL")) == {"/lines/1": "must be an object"}


def test_currency_must_be_supported_and_shared() -> None:
    assert problems_for(with_field(("lines", 0, "currency"), "GBP")) == {
        "/lines/0/currency": "is not a supported currency"
    }
    assert problems_for(with_field(("lines", 1, "currency"), "EUR")) == {
        "/lines": "must all use one currency"
    }


def test_type_guard_accepts_exactly_the_supported_currencies() -> None:
    assert [c for c in ["USD", "EUR", "PAB", "usd", "GBP", "", 1, None] if is_currency(c)] == [
        "USD",
        "EUR",
        "PAB",
    ]


# --- Timestamps ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "message"),
    [
        ("2026-12-07T10:00:00", "must include a UTC offset"),
        ("2026-12-07", "must include a UTC offset"),
        ("07/12/2026 10:00", "must be an ISO 8601 timestamp"),
        ("2026-02-30T10:00:00Z", "must be an ISO 8601 timestamp"),
        ("2026-12-07T10:00:00.000000000000000000000000000000Z", "must be an ISO 8601 timestamp"),
        (1765119600, "must be an ISO 8601 timestamp"),
    ],
)
def test_timestamps_need_a_valid_format_and_an_offset(value: object, message: str) -> None:
    assert problems_for(with_field(("placed_at",), value)) == {"/placed_at": message}


# --- Reporting -----------------------------------------------------------------


def test_all_problems_are_reported_together() -> None:
    data = valid()
    data["id"] = "bad"
    data["status"] = "lost"
    data["lines"][0]["quantity"] = 0
    data["lines"][1]["sku"] = "lower"
    assert set(problems_for(data)) == {"/id", "/status", "/lines/0/quantity", "/lines/1/sku"}


def test_messages_never_echo_submitted_values() -> None:
    secret = "card 4111 1111 1111 1111"  # noqa: S105 - a fake value that must not leak
    data = valid()
    for key in ["id", "customer", "status", "placed_at"]:
        data[key] = secret
    data["lines"][0]["sku"] = secret
    data["lines"][1]["currency"] = secret
    with pytest.raises(ParseError) as caught:
        parse_order(data)
    assert len(caught.value.problems) == 6
    assert secret not in repr(caught.value.problems)
    assert secret not in str(caught.value)


def test_problem_list_is_bounded() -> None:
    data = valid()
    for i in range(50):
        data[f"extra{i}"] = i
    with pytest.raises(ParseError) as caught:
        parse_order(data)
    assert len(caught.value.problems) == MAX_PROBLEMS
    assert caught.value.truncated is True
    assert str(caught.value) == "20 invalid field(s)"


def test_parse_error_is_a_value_error() -> None:
    with pytest.raises(ValueError, match="invalid field"):
        parse_order({})


# --- Money and exhaustive handling ---------------------------------------------


def test_money_adds_only_the_same_currency() -> None:
    assert Money(100, "USD") + Money(250, "USD") == Money(350, "USD")
    with pytest.raises(ValueError, match="different currencies"):
        Money(100, "USD") + Money(100, "EUR")


def test_money_is_immutable() -> None:
    amount = Money(100, "USD")
    with pytest.raises(dataclasses.FrozenInstanceError):
        amount.cents = 1  # type: ignore[misc]


def test_cast_silences_the_checker_but_the_runtime_check_still_fails() -> None:
    # mypy accepts both lines (see test_type_checker.py); only __post_init__ stops them.
    with pytest.raises(TypeError, match="cents must be an int"):
        Money(cast(int, "100"), "USD")
    with pytest.raises(TypeError, match="cents must be an int"):
        Money(True, "USD")
    with pytest.raises(ValueError, match="unsupported currency"):
        Money(100, cast(Currency, "GBP"))


@pytest.mark.parametrize(
    ("status", "action"),
    [
        (Status.PENDING, "collect payment"),
        (Status.PAID, "ship"),
        (Status.SHIPPED, "none"),
        (Status.CANCELLED, "none"),
    ],
)
def test_every_status_has_a_next_action(status: Status, action: str) -> None:
    assert next_action(status) == action
