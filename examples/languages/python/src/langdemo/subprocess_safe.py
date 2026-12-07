"""Run a command without a shell, with a timeout, and a bounded environment."""

from __future__ import annotations

import subprocess
from collections.abc import Sequence


def run(args: Sequence[str], *, timeout: float = 5.0) -> str:
    """Pass an argument list (never a shell string) so metacharacters stay data."""
    completed = subprocess.run(  # noqa: S603 - argument list, shell disabled, executable chosen by caller
        list(args),
        capture_output=True,
        text=True,
        timeout=timeout,
        check=True,
        env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
    )
    return completed.stdout
