import pytest
from discount import discount


@pytest.mark.parametrize(
    ("total", "expected"),
    [(9_999, 0), (10_000, 1_000), (10_009, 1_000), (20_000, 2_000), (0, 0)],
)
def test_discount_at_and_around_the_threshold(total: int, expected: int) -> None:
    assert discount(total) == expected


def test_negative_totals_are_refused() -> None:
    with pytest.raises(ValueError, match="negative"):
        discount(-1)
