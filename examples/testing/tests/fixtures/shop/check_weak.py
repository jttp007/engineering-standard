from discount import discount


def test_big_order_gets_ten_percent() -> None:
    assert discount(20_000) == 2_000


def test_small_order_gets_nothing() -> None:
    assert discount(5_000) == 0
