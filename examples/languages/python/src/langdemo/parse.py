"""Validate untrusted input. Type hints are not runtime checks: every field is verified here."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from typing import Final, Literal

_MISSING: Final = object()  # distinguishes an absent key from an explicit null
Role = Literal["member", "viewer"]
ROLES: Final[tuple[Role, ...]] = ("member", "viewer")
KNOWN: Final = frozenset({"email", "role", "displayName"})


@dataclass(frozen=True, slots=True)
class FieldError:
    field: str
    code: str


@dataclass(frozen=True, slots=True)
class CreateUser:
    email: str
    role: Role
    display_name: str | None


@dataclass(frozen=True, slots=True)
class Ok:
    value: CreateUser


@dataclass(frozen=True, slots=True)
class Failed:
    errors: tuple[FieldError, ...]


Result = Ok | Failed


def _has_control(text: str) -> bool:
    return any(unicodedata.category(ch) == "Cc" for ch in text)


def _parse_email(raw: object) -> str | FieldError:
    if raw is _MISSING:
        return FieldError("email", "required")
    if not isinstance(raw, str):
        return FieldError("email", "invalid_email")
    email = raw.strip()
    at = email.find("@")
    valid = (
        3 <= len(email) <= 254
        and at > 0
        and at == email.rfind("@")
        and at < len(email) - 1
        and not any(ch.isspace() for ch in email)
        and not _has_control(email)
        and "." in email[at + 1 :]
        and not email.endswith(".")
    )
    return email if valid else FieldError("email", "invalid_email")


def _parse_display_name(raw: object) -> str | FieldError | None:
    if raw is _MISSING:
        return None
    if not isinstance(raw, str):
        return FieldError("displayName", "invalid_type")
    name = raw.strip()
    if name == "":
        return FieldError("displayName", "required")
    if _has_control(name):
        return FieldError("displayName", "invalid_characters")
    if len(name) > 80:  # Python counts code points
        return FieldError("displayName", "too_long")
    return name


def parse_create_user(data: object) -> Result:
    if not isinstance(data, dict):
        return Failed((FieldError("$", "not_object"),))
    errors: list[FieldError] = []

    email = _parse_email(data.get("email", _MISSING))
    if isinstance(email, FieldError):
        errors.append(email)

    role: Role = "member"
    if "role" in data:
        raw_role = data["role"]
        match = next((r for r in ROLES if isinstance(raw_role, str) and r == raw_role), None)
        if match is None:
            errors.append(FieldError("role", "invalid_role"))
        else:
            role = match

    display_name = _parse_display_name(data.get("displayName", _MISSING))
    if isinstance(display_name, FieldError):
        errors.append(display_name)

    errors.extend(FieldError(str(k), "unknown_field") for k in sorted(set(data) - KNOWN))

    if errors or isinstance(email, FieldError) or isinstance(display_name, FieldError):
        return Failed(tuple(errors))
    return Ok(CreateUser(email, role, display_name))
