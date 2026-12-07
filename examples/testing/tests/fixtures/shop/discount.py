def discount(total_cents: int) -> int:
    """10 % off orders of 100.00 or more, rounded down to the cent."""
    if total_cents < 0:
        raise ValueError("negative total")
    if total_cents >= 10_000:
        return total_cents // 10
    return 0
