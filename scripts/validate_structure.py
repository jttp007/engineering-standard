#!/usr/bin/env python3
"""Check required repository paths, document metadata, and template sections."""

import sys
from validate_repository import (
    check_metadata, check_required_sections, check_structure, report,
    standard_markdown_files,
)


if __name__ == "__main__":
    errors = (
        check_structure()
        + check_metadata(standard_markdown_files())
        + check_required_sections()
    )
    sys.exit(report("Engineering Standards structure validation", errors))
