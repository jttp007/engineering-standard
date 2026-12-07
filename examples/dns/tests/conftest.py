from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from dnslab.records import Records

ZONES = Path(__file__).parent / "zones"

MakeRecords = Callable[..., Records]


@pytest.fixture
def records() -> Records:
    """example.com (the organization) and example.net (its providers)."""
    return Records.from_files(ZONES / "example.com.zone", ZONES / "example.net.zone")


@pytest.fixture
def make_records() -> MakeRecords:
    """Build records from (origin, zone text) pairs; each zone gets a SOA and NS."""

    def build(*pairs: tuple[str, str]) -> Records:
        loaded = []
        for origin, text in pairs:
            header = f"$TTL 3600\n@ SOA ns1.{origin} hostmaster.{origin} 1 7200 900 1209600 300\n"
            header += f"@ NS ns1.{origin}\n"
            loaded.extend(Records.from_text(origin, header + text).zones)
        return Records(*loaded)

    return build
