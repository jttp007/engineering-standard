"""Characterization tests: record what the legacy code does, then hold the refactor to it."""

from __future__ import annotations

import math
import random

import pytest

from dev.refactor import (
    Shadow,
    legacy_shipping_cost,
    shipping_cost,
    shipping_cost_v2,
)
from tests.golden_cases import COUNTRIES, WEIGHTS, grid, load_golden


def test_golden_file_still_describes_the_legacy_code() -> None:
    golden = load_golden()
    assert len(golden) == len(WEIGHTS) * len(COUNTRIES) * 2 == 128
    assert golden == grid()


def test_refactor_matches_every_golden_case() -> None:
    for case in load_golden():
        actual = shipping_cost(case["weight_kg"], case["country"], case["express"])
        assert actual == case["cost"], case


@pytest.mark.parametrize(
    ("weight", "country", "express", "cost"),
    [
        (5.0, "PA", False, 5.0),  # domestic: 5 kg is included
        (5.0, "US", False, 12.0),
        (5.0, "DE", False, 27.0),  # quirk: international pays the surcharge at exactly 5 kg
        (4.99, "DE", False, 25.0),
        (5.0, "pa", False, 5.0),  # quirk: lower-case "pa" is domestic ...
        (5.0, "us", False, 27.0),  # ... but lower-case "us" is international
        (10.0, "US", True, 54.0),  # express doubles below 50
        (10.0, "DE", True, 94.0),
        (20.0, "DE", True, 137.0),  # and adds 50 from 50 up
    ],
)
def test_named_quirks(weight: float, country: str, express: bool, cost: float) -> None:
    assert legacy_shipping_cost(weight, country, express) == cost
    assert shipping_cost(weight, country, express) == cost


def test_refactor_matches_legacy_on_random_inputs() -> None:
    rng = random.Random(20261207)
    countries = [*COUNTRIES, "Pa", "pA", "PA ", "Us", "ca", "mx", "GB", "PAN", "P"]
    edges = [5.0, 5.0 + 1e-12, 5.0 - 1e-12, 0.0, -0.0, -3.0, 1e9]
    for _ in range(20_000):
        weight = rng.choice(edges) if rng.random() < 0.1 else rng.uniform(-1.0, 200.0)
        country = rng.choice(countries)
        express = rng.random() < 0.5
        expected = legacy_shipping_cost(weight, country, express)
        assert shipping_cost(weight, country, express) == expected, (weight, country, express)


@pytest.mark.parametrize("weight", [math.nan, math.inf, -math.inf])
def test_refactor_matches_legacy_on_non_finite_weights(weight: float) -> None:
    for country in COUNTRIES:
        for express in (False, True):
            old = legacy_shipping_cost(weight, country, express)
            new = shipping_cost(weight, country, express)
            assert (math.isnan(old) and math.isnan(new)) or old == new


def test_approved_change_alters_exactly_the_expected_inputs() -> None:
    changed = {
        (c["weight_kg"], c["country"], c["express"])
        for c in load_golden()
        if shipping_cost_v2(c["weight_kg"], c["country"], c["express"]) != c["cost"]
    }
    expected = {(w, "us", e) for w in WEIGHTS for e in (False, True)}
    assert changed == expected
    assert shipping_cost_v2(5.0, " us ", False) == 12.0
    assert shipping_cost_v2(5.0, "Pa", False) == 5.0


# --- Shadow comparison ---------------------------------------------------------


def test_shadow_returns_the_primary_result_and_records_disagreements() -> None:
    shadow = Shadow(shipping_cost, shipping_cost_v2)
    assert shadow(5.0, "US", False) == 12.0
    assert shadow(5.0, "us", False) == 27.0  # callers still get the current behavior
    assert (shadow.calls, shadow.compared, shadow.mismatched) == (2, 2, 1)
    assert shadow.mismatches[0].args == (5.0, "us", False)
    assert (shadow.mismatches[0].primary, shadow.mismatches[0].candidate) == (27.0, 12.0)


def test_shadow_swallows_candidate_errors() -> None:
    def broken(weight_kg: float, country: str, express: bool) -> float:
        raise KeyError(country)

    shadow = Shadow(shipping_cost, broken)
    assert shadow(1.0, "PA", express=False) == 5.0
    assert shadow.mismatches[0].error == "KeyError"


def test_shadow_lets_primary_errors_through_without_running_the_candidate() -> None:
    calls: list[str] = []

    def primary(value: str) -> int:
        return int(value)

    def candidate(value: str) -> int:
        calls.append(value)
        return 0

    shadow = Shadow(primary, candidate)
    with pytest.raises(ValueError, match="invalid literal"):
        shadow("not a number")
    assert calls == []


def test_shadow_sampling_and_custom_equality() -> None:
    flags = iter([True, False, True])

    def nearly(weight_kg: float, country: str, express: bool) -> float:
        # Same parameter names as the primary: a lambda with other names is a type error,
        # because callers may pass the arguments by keyword.
        return shipping_cost(weight_kg, country, express) + 0.001

    shadow = Shadow(
        shipping_cost,
        nearly,
        equal=lambda a, b: abs(a - b) < 0.01,
        sample=lambda: next(flags),
    )
    for _ in range(3):
        shadow(1.0, "PA", False)
    assert (shadow.calls, shadow.compared, shadow.mismatched) == (3, 2, 0)


def test_shadow_bounds_what_it_stores() -> None:
    shadow = Shadow(shipping_cost, shipping_cost_v2, max_recorded=5)
    for i in range(50):
        shadow(float(i), "us", False)
    assert shadow.mismatched == 50
    assert len(shadow.mismatches) == 5
