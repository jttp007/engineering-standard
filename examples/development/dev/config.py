"""Configuration read once at startup, validated, and frozen.

Every value comes from an untrusted string. The loader collects every problem,
names the key but never the value (a value can be a secret), and refuses to
start rather than guessing a default for a required setting.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field

_PORT = re.compile(r"[0-9]{1,5}")  # ASCII digits only; int() also accepts "٨٠", " 80", "8_0"
_ORIGIN = re.compile(r"https://[a-z0-9.-]+(:[0-9]{1,5})?")


class ConfigError(ValueError):
    def __init__(self, problems: list[str]) -> None:
        self.problems = tuple(problems)
        super().__init__("invalid configuration: " + "; ".join(self.problems))


@dataclass(frozen=True, slots=True)
class Config:
    database_url: str = field(repr=False)  # holds a password; keep it out of logs and tracebacks
    port: int
    debug: bool
    allowed_origins: tuple[str, ...]


def load_config(env: Mapping[str, str]) -> Config:
    problems: list[str] = []

    database_url = env.get("DATABASE_URL", "")
    if not database_url:
        problems.append("DATABASE_URL is required")
    elif not database_url.startswith("postgresql://"):
        problems.append("DATABASE_URL must be a postgresql:// URL")

    raw_port = env.get("PORT", "8080")
    port = 0
    if _PORT.fullmatch(raw_port) and 1 <= int(raw_port) <= 65535:
        port = int(raw_port)
    else:
        problems.append("PORT must be a number from 1 to 65535")

    raw_debug = env.get("DEBUG", "false")
    if raw_debug not in ("true", "false"):  # bool("false") is True
        problems.append('DEBUG must be "true" or "false"')
    debug = raw_debug == "true"

    origins: list[str] = []
    raw_origins = env.get("ALLOWED_ORIGINS", "")
    if raw_origins:
        for entry in raw_origins.split(","):
            origin = entry.strip()
            if _ORIGIN.fullmatch(origin):
                origins.append(origin)
            else:
                problems.append("ALLOWED_ORIGINS entries must be https:// origins without a path")
                break

    if problems:
        raise ConfigError(problems)
    return Config(database_url, port, debug, tuple(origins))
