"""A legacy function, its behavior-preserving refactor, and an approved change.

`legacy_shipping_cost` has quirks that callers may depend on: lower-case "pa"
is domestic but lower-case "us" is international, and a 5 kg international
parcel already pays the 2.00 surcharge. The refactor keeps every quirk, which
the characterization tests prove; the one approved behavior change lives in
`shipping_cost_v2` so it can be reviewed on its own.
`Shadow` runs a candidate beside the current implementation in production and
records disagreements without affecting callers.
"""

from __future__ import annotations

import operator
from collections.abc import Callable
from dataclasses import dataclass


def legacy_shipping_cost(weight_kg: float, country: str, express: bool) -> float:
    if country == "PA" or country == "pa":
        cost = 5.0
        if weight_kg > 5:
            cost = cost + (weight_kg - 5) * 1.5
    elif country in ("US", "CA", "MX"):
        cost = 12.0
        if weight_kg > 5:
            cost = cost + (weight_kg - 5) * 3
    else:
        cost = 25.0
        if weight_kg >= 5:
            cost = cost + (weight_kg - 5) * 4 + 2
    if express:
        if cost < 50:  # noqa: SIM108 - legacy code, kept exactly as found
            cost = cost * 2
        else:
            cost = cost + 50
    return round(cost, 2)


INCLUDED_KG = 5.0
EXPRESS_DOUBLING_BELOW = 50.0
EXPRESS_FLAT_FEE = 50.0


@dataclass(frozen=True, slots=True)
class Zone:
    base: float
    per_extra_kg: float
    surcharge: float  # charged from INCLUDED_KG up, inclusive


DOMESTIC = Zone(5.0, 1.5, 0.0)
NORTH_AMERICA = Zone(12.0, 3.0, 0.0)
INTERNATIONAL = Zone(25.0, 4.0, 2.0)

# Case-sensitive on purpose: the legacy code treats "pa" as domestic and "us" as
# international, and existing callers may rely on it.
_ZONES: dict[str, Zone] = {
    "PA": DOMESTIC,
    "pa": DOMESTIC,
    "US": NORTH_AMERICA,
    "CA": NORTH_AMERICA,
    "MX": NORTH_AMERICA,
}


def zone_for(country: str) -> Zone:
    return _ZONES.get(country, INTERNATIONAL)


def _ground_cost(weight_kg: float, zone: Zone) -> float:
    # The legacy code used `>` for two zones and `>=` for one. At exactly 5 kg the
    # per-kg term is zero, so `>=` everywhere gives the same result and the quirk is
    # just the international surcharge. NaN still compares false and pays the base.
    if not weight_kg >= INCLUDED_KG:
        return zone.base
    # Same operations in the same order as the legacy code, so floats round identically.
    return zone.base + (weight_kg - INCLUDED_KG) * zone.per_extra_kg + zone.surcharge


def _with_express(cost: float) -> float:
    return cost * 2 if cost < EXPRESS_DOUBLING_BELOW else cost + EXPRESS_FLAT_FEE


def shipping_cost(weight_kg: float, country: str, express: bool) -> float:
    cost = _ground_cost(weight_kg, zone_for(country))
    return round(_with_express(cost) if express else cost, 2)


def shipping_cost_v2(weight_kg: float, country: str, express: bool) -> float:
    """Approved change: country codes are case-insensitive and trimmed."""
    return shipping_cost(weight_kg, country.strip().upper(), express)


@dataclass(frozen=True, slots=True)
class Mismatch:
    args: tuple[object, ...]
    primary: object
    candidate: object
    error: str | None  # the candidate's exception type, if it raised


class Shadow[**P, T]:
    """Call `primary` and return its result; also call `candidate` and record differences.

    Only for code without side effects: a shadowed write would happen twice.
    The candidate's exceptions are recorded and never reach the caller, and the
    number of stored mismatches is bounded.
    """

    def __init__(
        self,
        primary: Callable[P, T],
        candidate: Callable[P, T],
        *,
        equal: Callable[[T, T], bool] = operator.eq,
        sample: Callable[[], bool] = lambda: True,
        max_recorded: int = 100,
    ) -> None:
        self._primary = primary
        self._candidate = candidate
        self._equal = equal
        self._sample = sample
        self._max_recorded = max_recorded
        self.calls = 0
        self.compared = 0
        self.mismatched = 0
        self.mismatches: list[Mismatch] = []

    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> T:
        result = self._primary(*args, **kwargs)
        self.calls += 1
        if not self._sample():
            return result
        self.compared += 1
        try:
            candidate = self._candidate(*args, **kwargs)
        except Exception as exc:  # the candidate must never break the caller
            self._record(Mismatch(args, result, None, type(exc).__name__))
            return result
        if not self._equal(result, candidate):
            self._record(Mismatch(args, result, candidate, None))
        return result

    def _record(self, mismatch: Mismatch) -> None:
        self.mismatched += 1
        if len(self.mismatches) < self._max_recorded:
            self.mismatches.append(mismatch)
