"""Shared fixtures. Every test here needs a local Docker daemon and starts its own throwaway cluster."""

from __future__ import annotations

import pytest

from replab import docker


@pytest.fixture(scope="session")
def docker_ready() -> None:
    if not docker.available():
        pytest.skip("a running Docker daemon is required for the cluster tests")
