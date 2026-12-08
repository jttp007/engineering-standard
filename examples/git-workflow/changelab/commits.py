"""Conventional Commits 1.0.0: parse a commit message and derive the version bump it implies.

https://www.conventionalcommits.org/en/v1.0.0/
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

Bump = Literal["major", "minor", "patch"]

HEADER = re.compile(
    r"^(?P<type>[A-Za-z]+)(?:\((?P<scope>[^()\s][^()]*)\))?(?P<bang>!)?: (?P<description>\S.*)$"
)
FOOTER = re.compile(
    r"^(?P<token>BREAKING CHANGE|BREAKING-CHANGE|[A-Za-z][A-Za-z-]*)(?:: | #)(?P<value>.*)$"
)


@dataclass(frozen=True)
class Commit:
    type: str
    scope: str | None
    description: str
    breaking: bool
    body: str = ""
    footers: tuple[tuple[str, str], ...] = field(default_factory=tuple)


def _split_footers(paragraphs: list[str]) -> tuple[list[str], list[tuple[str, str]]]:
    """The last paragraph is the footer block when its first line is a footer."""
    if len(paragraphs) < 1 or not FOOTER.match(paragraphs[-1].split("\n", 1)[0]):
        return paragraphs, []
    footers: list[tuple[str, str]] = []
    for line in paragraphs[-1].split("\n"):
        match = FOOTER.match(line)
        if match:
            footers.append((match["token"], match["value"]))
        elif footers:  # a footer value may continue on the next lines
            token, value = footers[-1]
            footers[-1] = (token, f"{value}\n{line}")
    return paragraphs[:-1], footers


def parse(message: str) -> Commit:
    """Parse a message or raise ValueError saying which rule it breaks."""
    text = message.replace("\r\n", "\n").strip("\n")
    header, _, rest = text.partition("\n")
    match = HEADER.match(header)
    if match is None:
        raise ValueError(
            "the first line must be '<type>[(scope)][!]: <description>', "
            "with a space after the colon"
        )
    if rest and not rest.startswith("\n"):
        raise ValueError("the body must be separated from the description by a blank line")
    paragraphs = [p for p in re.split(r"\n{2,}", rest.strip("\n")) if p] if rest else []
    for line in rest.split("\n"):
        token = re.match(r"^(breaking[ -]change)(?:: | #)", line, flags=re.IGNORECASE)
        if token and token[1] not in ("BREAKING CHANGE", "BREAKING-CHANGE"):
            raise ValueError("BREAKING CHANGE must be written in uppercase")
    body_paragraphs, footers = _split_footers(paragraphs)
    breaking = match["bang"] is not None or any(
        t in ("BREAKING CHANGE", "BREAKING-CHANGE") for t, _ in footers
    )
    return Commit(
        type=match["type"].lower(),
        scope=match["scope"],
        description=match["description"],
        breaking=breaking,
        body="\n\n".join(body_paragraphs),
        footers=tuple(footers),
    )


def bump(messages: list[str]) -> Bump | None:
    """The Semantic Versioning bump for a set of commits: a breaking change is major, a feat is
    minor, a fix is patch, and other types alone release nothing."""
    commits = [parse(message) for message in messages]
    if any(c.breaking for c in commits):
        return "major"
    if any(c.type == "feat" for c in commits):
        return "minor"
    if any(c.type == "fix" for c in commits):
        return "patch"
    return None
