#!/usr/bin/env python3
"""A server-side pre-receive hook that refuses a push when any pushed commit adds a credential.

Git runs it in the receiving repository with "<old> <new> <ref>" lines on standard input, and
refuses the whole push when it exits non-zero. It checks every new commit, not only the tip.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from changelab.secrets import scan_push


def main() -> int:
    updates = []
    for line in sys.stdin:
        old, new, ref = line.split()
        updates.append((old, new, ref))
    findings = scan_push(Path.cwd(), updates)
    for finding in findings:
        print(
            f"rejected: {finding.kind} added in {finding.commit[:12]} ({finding.path})",
            file=sys.stderr,
        )
    if findings:
        print(
            "Remove the credential from every commit, rotate it, and push again.", file=sys.stderr
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
