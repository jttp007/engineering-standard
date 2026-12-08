"""Semantic Versioning 2.0.0, checked against the examples in the specification."""

from __future__ import annotations

import itertools

import pytest

from changelab.commits import bump
from changelab.semver import Version

V = Version.parse


def test_precedence_follows_the_specification_examples() -> None:
    chain = [
        "1.0.0-alpha",
        "1.0.0-alpha.1",
        "1.0.0-alpha.beta",
        "1.0.0-beta",
        "1.0.0-beta.2",
        "1.0.0-beta.11",
        "1.0.0-rc.1",
        "1.0.0",
        "2.0.0",
        "2.1.0",
        "2.1.1",
    ]
    versions = [V(text) for text in chain]
    assert versions == sorted(reversed(versions))
    assert all(a < b for a, b in itertools.pairwise(versions))


def test_numeric_identifiers_compare_as_numbers() -> None:
    assert V("1.0.0-beta.2") < V("1.0.0-beta.11")
    assert V("1.10.0") > V("1.9.0")


def test_build_metadata_does_not_affect_precedence() -> None:
    assert V("1.0.0+20130313144700") == V("1.0.0+exp.sha.5114f85")
    assert str(V("1.0.0-alpha+001")) == "1.0.0-alpha+001"


@pytest.mark.parametrize(
    "text", ["01.0.0", "1.0", "1.0.0-01", "v1.0.0", "1.0.0-", "1.0.0+", "1.0.0-alpha..1"]
)
def test_invalid_versions_are_refused(text: str) -> None:
    with pytest.raises(ValueError, match="not a semantic version"):
        V(text)


@pytest.mark.parametrize(
    ("kind", "expected"), [("patch", "1.4.3"), ("minor", "1.5.0"), ("major", "2.0.0")]
)
def test_bump_resets_lower_fields(kind: str, expected: str) -> None:
    assert str(V("1.4.2").bump(kind)) == expected  # type: ignore[arg-type]


def test_major_zero_and_pre_releases_need_an_explicit_choice() -> None:
    with pytest.raises(ValueError, match="no compatibility promise"):
        V("0.3.1").bump("minor")
    with pytest.raises(ValueError, match="pre-release"):
        V("1.0.0-rc.1").bump("patch")


def test_next_version_from_commits() -> None:
    kind = bump(["fix: handle empty input", "feat(cli): add --json"])
    assert kind == "minor"
    assert str(V("2.3.4").bump(kind)) == "2.4.0"
