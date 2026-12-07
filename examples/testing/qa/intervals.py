"""Merging booked time ranges: a small function with a classic edge case.

Ranges are half-open, [start, end): a booking from 9 to 10 and one from 10 to
11 touch and merge into 9 to 11.
"""

from __future__ import annotations

from collections.abc import Iterable

Interval = tuple[int, int]


def _checked(intervals: Iterable[Interval]) -> list[Interval]:
    items = list(intervals)
    for start, end in items:
        if start >= end:
            raise ValueError(f"empty or reversed range [{start}, {end})")
    return items


def merge(intervals: Iterable[Interval]) -> list[Interval]:
    merged: list[Interval] = []
    for start, end in sorted(_checked(intervals)):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def merge_naive(intervals: Iterable[Interval]) -> list[Interval]:
    """The same function with a bug that typical example tests do not reach: a range
    entirely inside the previous one shortens it."""
    merged: list[Interval] = []
    for start, end in sorted(_checked(intervals)):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], end)
        else:
            merged.append((start, end))
    return merged
