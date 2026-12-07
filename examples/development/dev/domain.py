"""Typed domain values and the one parser that turns untrusted JSON into them.

Static types describe what the code expects; they do not check data that
arrives at runtime. `parse_order` is the single place where decoded JSON
becomes an `Order`. It checks every field, reports every problem at once with
a JSON Pointer (RFC 6901), and never echoes a submitted value back. Code after
it can rely on the types.
"""

from __future__ import annotations

import enum
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal, NewType, TypeGuard, assert_never, get_args

UserId = NewType("UserId", str)
OrderId = NewType("OrderId", str)
Currency = Literal["USD", "EUR", "PAB"]
CURRENCIES: frozenset[str] = frozenset(get_args(Currency))

Problem = tuple[str, str]  # (JSON Pointer, message)
MAX_PROBLEMS = 20


def is_currency(value: object) -> TypeGuard[Currency]:
    """A type guard is a promise the checker trusts, so keep it this small and test it."""
    return isinstance(value, str) and value in CURRENCIES


class ParseError(ValueError):
    """Every problem found in one input, each with a JSON Pointer and a fixed message."""

    def __init__(self, problems: Sequence[Problem], *, truncated: bool = False) -> None:
        self.problems: tuple[Problem, ...] = tuple(problems)
        self.truncated = truncated
        super().__init__(f"{len(self.problems)} invalid field(s)")


@dataclass(frozen=True, slots=True)
class Money:
    """An amount in minor units. Floats never hold money."""

    cents: int
    currency: Currency

    def __post_init__(self) -> None:
        # The annotations are not enforced at runtime, and `cast()` or `Any` can
        # get a wrong value past the type checker, so the invariant is checked here.
        if type(self.cents) is not int:  # bool is a subclass of int
            raise TypeError("cents must be an int")
        if self.currency not in CURRENCIES:
            raise ValueError("unsupported currency")

    def __add__(self, other: Money) -> Money:
        if not isinstance(other, Money):
            return NotImplemented
        if self.currency != other.currency:
            raise ValueError("cannot add amounts in different currencies")
        return Money(self.cents + other.cents, self.currency)


class Status(enum.Enum):
    PENDING = "pending"
    PAID = "paid"
    SHIPPED = "shipped"
    CANCELLED = "cancelled"


def next_action(status: Status) -> str:
    """Exhaustive: adding a status without a case here is a type error."""
    match status:
        case Status.PENDING:
            return "collect payment"
        case Status.PAID:
            return "ship"
        case Status.SHIPPED | Status.CANCELLED:
            return "none"
        case _:
            assert_never(status)


@dataclass(frozen=True, slots=True)
class Line:
    sku: str
    quantity: int
    unit_price: Money

    @property
    def total(self) -> Money:
        return Money(self.unit_price.cents * self.quantity, self.unit_price.currency)


@dataclass(frozen=True, slots=True)
class Order:
    id: OrderId
    customer: UserId
    status: Status
    lines: tuple[Line, ...]  # never empty; one currency
    placed_at: datetime  # always UTC
    note: str | None

    def total(self) -> Money:
        total = self.lines[0].total
        for line in self.lines[1:]:
            total = total + line.total
        return total


ORDER_ID = re.compile(r"ord_[a-z0-9]{8,32}")
USER_ID = re.compile(r"usr_[a-z0-9]{8,32}")
SKU = re.compile(r"[A-Z0-9-]{1,32}")
MAX_LINES = 100
MAX_QUANTITY = 999
MAX_UNIT_PRICE_CENTS = 10_000_000
MAX_NOTE_CHARS = 500
MAX_TIMESTAMP_CHARS = 40

_ORDER_FIELDS = frozenset({"id", "customer", "status", "lines", "placed_at", "note"})
_REQUIRED_ORDER_FIELDS = ("id", "customer", "status", "lines", "placed_at")
_LINE_FIELDS = frozenset({"sku", "quantity", "unit_price_cents", "currency"})


def pointer(*tokens: str | int) -> str:
    """Build a JSON Pointer, escaping `~` and `/` as RFC 6901 requires."""
    return "".join("/" + str(t).replace("~", "~0").replace("/", "~1") for t in tokens)


class _Problems:
    def __init__(self) -> None:
        self.items: list[Problem] = []
        self.truncated = False

    def add(self, where: str, message: str) -> None:
        if len(self.items) < MAX_PROBLEMS:
            self.items.append((where, message))
        else:
            self.truncated = True


def _object(value: object, where: str, problems: _Problems) -> dict[str, object] | None:
    if not isinstance(value, dict):
        problems.add(where, "must be an object")
        return None
    return {str(key): item for key, item in value.items()}


def _fields(
    obj: dict[str, object],
    allowed: frozenset[str],
    required: Sequence[str],
    path: tuple[str | int, ...],
    problems: _Problems,
) -> None:
    for key in obj:
        if key not in allowed:
            problems.add(pointer(*path, key), "unknown field")
    for key in required:
        if key not in obj:
            problems.add(pointer(*path, key), "required")


def _text(value: object, pattern: re.Pattern[str], where: str, problems: _Problems) -> str | None:
    if not isinstance(value, str):
        problems.add(where, "must be a string")
        return None
    # fullmatch, not match: `$` would also accept a trailing newline.
    if pattern.fullmatch(value) is None:
        problems.add(where, "has an invalid format")
        return None
    return value


def _integer(value: object, low: int, high: int, where: str, problems: _Problems) -> int | None:
    if type(value) is not int:  # rejects true/false and 2.0
        problems.add(where, "must be an integer")
        return None
    if not low <= value <= high:
        problems.add(where, f"must be between {low} and {high}")
        return None
    return value


def _timestamp(value: object, where: str, problems: _Problems) -> datetime | None:
    if not isinstance(value, str) or len(value) > MAX_TIMESTAMP_CHARS:
        problems.add(where, "must be an ISO 8601 timestamp")
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        problems.add(where, "must be an ISO 8601 timestamp")
        return None
    if parsed.utcoffset() is None:
        problems.add(where, "must include a UTC offset")
        return None
    return parsed.astimezone(UTC)


def _line(value: object, index: int, problems: _Problems) -> Line | None:
    path: tuple[str | int, ...] = ("lines", index)
    obj = _object(value, pointer(*path), problems)
    if obj is None:
        return None
    _fields(obj, _LINE_FIELDS, sorted(_LINE_FIELDS), path, problems)
    sku = _text(obj.get("sku"), SKU, pointer(*path, "sku"), problems) if "sku" in obj else None
    quantity = (
        _integer(obj["quantity"], 1, MAX_QUANTITY, pointer(*path, "quantity"), problems)
        if "quantity" in obj
        else None
    )
    price = (
        _integer(
            obj["unit_price_cents"],
            0,
            MAX_UNIT_PRICE_CENTS,
            pointer(*path, "unit_price_cents"),
            problems,
        )
        if "unit_price_cents" in obj
        else None
    )
    currency: Currency | None = None
    if "currency" in obj:
        raw = obj["currency"]
        if is_currency(raw):
            currency = raw
        else:
            problems.add(pointer(*path, "currency"), "is not a supported currency")
    if sku is None or quantity is None or price is None or currency is None:
        return None
    return Line(sku, quantity, Money(price, currency))


def parse_order(data: object) -> Order:
    """Return a valid `Order` or raise `ParseError` listing every problem."""
    problems = _Problems()
    obj = _object(data, "", problems)
    if obj is None:
        raise ParseError(problems.items)
    _fields(obj, _ORDER_FIELDS, _REQUIRED_ORDER_FIELDS, (), problems)

    order_id = _text(obj["id"], ORDER_ID, "/id", problems) if "id" in obj else None
    customer = _text(obj["customer"], USER_ID, "/customer", problems) if "customer" in obj else None

    status: Status | None = None
    if "status" in obj:
        raw_status = obj["status"]
        if isinstance(raw_status, str) and raw_status in {s.value for s in Status}:
            status = Status(raw_status)
        else:
            problems.add("/status", "is not a known status")

    placed_at = _timestamp(obj["placed_at"], "/placed_at", problems) if "placed_at" in obj else None

    note: str | None = None
    raw_note = obj.get("note")  # absent and null both mean "no note"
    if raw_note is not None:
        if not isinstance(raw_note, str):
            problems.add("/note", "must be a string or null")
        elif len(raw_note) > MAX_NOTE_CHARS:
            problems.add("/note", f"must be at most {MAX_NOTE_CHARS} characters")
        else:
            note = raw_note

    lines: list[Line] = []
    lines_ok = False
    if "lines" in obj:
        raw_lines = obj["lines"]
        if not isinstance(raw_lines, list):
            problems.add("/lines", "must be an array")
        elif not 1 <= len(raw_lines) <= MAX_LINES:
            problems.add("/lines", f"must have between 1 and {MAX_LINES} items")
        else:
            parsed = [_line(item, i, problems) for i, item in enumerate(raw_lines)]
            lines = [line for line in parsed if line is not None]
            lines_ok = len(lines) == len(raw_lines)
            if lines_ok and len({line.unit_price.currency for line in lines}) > 1:
                problems.add("/lines", "must all use one currency")
                lines_ok = False

    # Every branch that leaves a value unset also records a problem; checking the
    # values too narrows the types without `assert`, which `python -O` removes.
    if (
        problems.items
        or problems.truncated
        or order_id is None
        or customer is None
        or status is None
        or placed_at is None
        or not lines_ok
    ):
        raise ParseError(problems.items, truncated=problems.truncated)
    return Order(OrderId(order_id), UserId(customer), status, tuple(lines), placed_at, note)
