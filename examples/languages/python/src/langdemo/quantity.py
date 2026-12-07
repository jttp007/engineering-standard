"""Boundary checks for values that type hints cannot protect."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation


def parse_quantity(value: object) -> int:
    """bool is a subclass of int, so isinstance(True, int) is true: reject it explicitly."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError("quantity must be a positive integer")
    return value


def parse_money(text: str) -> Decimal:
    """Money is a Decimal built from text, never a float."""
    try:
        amount = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError("amount is not a number") from exc
    if not amount.is_finite() or amount != amount.quantize(Decimal("0.01")):
        raise ValueError("amount must be finite with at most two decimal places")
    return amount
