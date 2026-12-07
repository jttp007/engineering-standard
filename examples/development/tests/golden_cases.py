"""The characterization grid for the shipping refactor.

`tests/golden/shipping.json` was written from `legacy_shipping_cost` before the
refactor and is reviewed like code. After an approved behavior change, rewrite
it with `python -m tests.golden_cases` and review the diff.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TypedDict

from dev.refactor import legacy_shipping_cost

GOLDEN = Path(__file__).parent / "golden" / "shipping.json"
WEIGHTS = [0.0, 0.5, 4.99, 5.0, 5.01, 10.0, 33.3, 100.0]
COUNTRIES = ["PA", "pa", "US", "us", "CA", "MX", "DE", ""]


class Case(TypedDict):
    weight_kg: float
    country: str
    express: bool
    cost: float


def grid() -> list[Case]:
    return [
        Case(weight_kg=w, country=c, express=e, cost=legacy_shipping_cost(w, c, e))
        for w in WEIGHTS
        for c in COUNTRIES
        for e in (False, True)
    ]


def load_golden() -> list[Case]:
    cases: list[Case] = json.loads(GOLDEN.read_text())
    return cases


def write_golden() -> None:
    lines = ",\n".join(" " + json.dumps(case) for case in grid())
    GOLDEN.write_text("[\n" + lines + "\n]\n")  # one case per line keeps diffs reviewable


if __name__ == "__main__":
    write_golden()
