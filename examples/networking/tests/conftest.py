from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest

from netlab.certs import TestCA


@dataclass(frozen=True)
class PKI:
    internal: TestCA  # the CA that clients are configured to trust
    attacker: TestCA  # a CA that nobody trusts, standing in for an interceptor


@pytest.fixture(scope="session")
def pki(tmp_path_factory: pytest.TempPathFactory) -> PKI:
    directory: Path = tmp_path_factory.mktemp("pki")
    return PKI(TestCA(directory, "Example Internal CA"), TestCA(directory, "Attacker CA"))
