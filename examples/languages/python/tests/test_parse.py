from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from langdemo.parse import CreateUser, FieldError, Ok, parse_create_user

VECTORS: list[dict[str, Any]] = json.loads(
    (Path(__file__).resolve().parents[2] / "vectors" / "create-user.json").read_text(
        encoding="utf-8"
    )
)


@pytest.mark.parametrize("vector", VECTORS, ids=[v["name"] for v in VECTORS])
def test_shared_vector(vector: dict[str, Any]) -> None:
    result = parse_create_user(vector["input"])
    if vector["ok"]:
        assert isinstance(result, Ok)
        expected = vector["value"]
        assert result.value == CreateUser(
            expected["email"], expected["role"], expected["displayName"]
        )
    else:
        assert not isinstance(result, Ok)
        assert [(e.field, e.code) for e in result.errors] == [
            (e["field"], e["code"]) for e in vector["errors"]
        ]


def test_error_objects_are_immutable() -> None:
    error = FieldError("email", "required")
    with pytest.raises(AttributeError):
        error.code = "x"  # type: ignore[misc]
