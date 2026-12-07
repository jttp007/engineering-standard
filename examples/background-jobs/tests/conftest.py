from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest

from jobs.db import connect


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "jobs.db"


@pytest.fixture
def db(path: Path) -> Iterator[sqlite3.Connection]:
    conn = connect(path)
    yield conn
    conn.close()


@pytest.fixture
def other(path: Path, db: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """A second connection to the same file: another worker or scheduler replica."""
    conn = connect(path)
    yield conn
    conn.close()
