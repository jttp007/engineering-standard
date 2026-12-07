import itertools
from collections.abc import Callable

import pytest
from hypothesis import find, given
from hypothesis import strategies as st

from qa.intervals import Interval, merge, merge_naive

Merge = Callable[[list[Interval]], list[Interval]]

# Ranges inside a small day so that ranges often overlap, touch, and contain each other.
ranges = st.builds(
    lambda start, length: (start, start + length), st.integers(0, 50), st.integers(1, 20)
)
bookings = st.lists(ranges, max_size=12)


def covered(intervals: list[Interval]) -> set[int]:
    return {point for start, end in intervals for point in range(start, end)}


# Example tests: the cases people usually write. Both implementations pass them.
@pytest.mark.parametrize("implementation", [merge, merge_naive])
@pytest.mark.parametrize(
    ("given_ranges", "expected"),
    [
        ([], []),
        ([(9, 10)], [(9, 10)]),
        ([(9, 10), (10, 11)], [(9, 11)]),  # touching ranges merge
        ([(9, 11), (10, 12)], [(9, 12)]),  # overlapping ranges merge
        ([(13, 14), (9, 10)], [(9, 10), (13, 14)]),  # unsorted input, a gap stays
    ],
)
def test_typical_examples(
    implementation: Merge, given_ranges: list[Interval], expected: list[Interval]
) -> None:
    assert implementation(given_ranges) == expected


def test_empty_or_reversed_ranges_are_refused() -> None:
    for bad in ([(10, 10)], [(11, 10)]):
        with pytest.raises(ValueError, match="empty or reversed"):
            merge(bad)


# Properties: what must hold for every input.
@given(bookings)
def test_merged_ranges_are_sorted_and_separated_by_gaps(intervals: list[Interval]) -> None:
    result = merge(intervals)
    assert all(start < end for start, end in result)
    assert all(left[1] < right[0] for left, right in itertools.pairwise(result))


@given(bookings)
def test_merging_covers_exactly_the_booked_time(intervals: list[Interval]) -> None:
    assert covered(merge(intervals)) == covered(intervals)


@given(bookings)
def test_merging_is_idempotent_and_ignores_order(intervals: list[Interval]) -> None:
    result = merge(intervals)
    assert merge(result) == result
    assert merge(list(reversed(intervals))) == result


def test_a_property_finds_the_bug_the_examples_missed() -> None:
    def loses_time(intervals: list[Interval]) -> bool:
        return covered(merge_naive(intervals)) != covered(intervals)

    smallest = find(bookings, loses_time)  # searched, then shrunk to a minimal case
    assert len(smallest) == 2
    (outer_start, outer_end), (inner_start, inner_end) = sorted(smallest)
    assert outer_start <= inner_start  # one range starts inside the other...
    assert inner_end < outer_end  # ...and ends before it
