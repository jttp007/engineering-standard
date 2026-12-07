"""Consumer-driven contracts and compatibility rules for JSON messages.

A consumer states the fields it reads and their types; the provider's real
responses are checked against every consumer's expectations. Extra fields are
ignored (consumers are tolerant readers), so providers may add fields freely.
For schema changes, what breaks depends on the direction: removing a response
field breaks readers, while adding a required request field breaks senders.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

TYPES: dict[str, tuple[type, ...]] = {
    "string": (str,),
    "integer": (int,),
    "number": (int, float),
    "boolean": (bool,),
    "object": (dict,),
    "array": (list,),
}


def _is(value: object, kind: str) -> bool:
    if kind not in TYPES:
        raise ValueError(f"unknown type {kind!r}")
    if isinstance(value, bool) and kind in ("integer", "number"):
        return False  # JSON true is not a number, although Python's bool is an int
    return isinstance(value, TYPES[kind])


def verify(message: Mapping[str, object], expectations: Mapping[str, str]) -> list[str]:
    """Problems with ``message`` for a consumer that reads ``expectations`` (field -> type)."""
    problems = []
    for field, kind in expectations.items():
        if field not in message:
            problems.append(f"missing field {field!r}")
        elif not _is(message[field], kind):
            problems.append(f"field {field!r} is not {kind}")
    return problems


@dataclass(frozen=True, slots=True)
class Field:
    kind: str
    required: bool = True


class Direction(StrEnum):
    RESPONSE = "response"  # the provider writes, consumers read
    REQUEST = "request"  # consumers write, the provider reads


def breaking_changes(
    old: Mapping[str, Field], new: Mapping[str, Field], direction: Direction
) -> list[str]:
    problems = []
    for name, before in old.items():
        after = new.get(name)
        if after is None:
            if direction is Direction.RESPONSE:
                problems.append(f"removed response field {name!r}")
            continue  # the provider may stop reading a request field
        if after.kind != before.kind:
            problems.append(f"changed type of {name!r} from {before.kind} to {after.kind}")
        if direction is Direction.RESPONSE and before.required and not after.required:
            problems.append(f"response field {name!r} may now be missing")
        if direction is Direction.REQUEST and after.required and not before.required:
            problems.append(f"request field {name!r} is now required")
    for name, after in new.items():
        if name not in old and direction is Direction.REQUEST and after.required:
            problems.append(f"new required request field {name!r}")
    return problems
