from __future__ import annotations

import itertools
import json
import logging
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import pytest

from obs.app import App
from obs.logs import JsonFormatter
from obs.telemetry import Telemetry, build
from obs.worker import Worker

TRACE_ID = "4bf92f3577b34da6a3ce929d0e0e4736"
PARENT_ID = "00f067aa0ba902b7"
TRACEPARENT = f"00-{TRACE_ID}-{PARENT_ID}-01"

_names = itertools.count()


class Capture(logging.Handler):
    """Keeps each formatted record as parsed JSON."""

    def __init__(self) -> None:
        super().__init__()
        self.setFormatter(JsonFormatter(service="orders", environment="test"))
        self.records: list[dict[str, Any]] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(json.loads(self.format(record)))

    def events(self, name: str) -> list[dict[str, Any]]:
        return [record for record in self.records if record["event.name"] == name]


def capture(kind: str, level: int = logging.DEBUG) -> tuple[logging.Logger, Capture]:
    logger = logging.getLogger(f"test.{kind}.{next(_names)}")
    logger.setLevel(level)
    logger.propagate = False
    handler = Capture()
    logger.addHandler(handler)
    return logger, handler


class Ticker:
    """A clock that advances by ``step`` seconds on every reading."""

    def __init__(self, step: float = 0.05) -> None:
        self.now = 1000.0
        self.step = step

    def __call__(self) -> float:
        value = self.now
        self.now += self.step
        return value


@dataclass
class Harness:
    app: App
    worker: Worker
    telemetry: Telemetry
    log: Capture
    audit: Capture
    worker_log: Capture


def ids() -> Iterator[str]:
    return (f"id-{n}" for n in itertools.count(1))


def make(telemetry: Telemetry, *, diagnostic_level: int = logging.DEBUG) -> Harness:
    log, log_capture = capture("app", diagnostic_level)
    audit, audit_capture = capture("audit", logging.INFO)
    worker_log, worker_capture = capture("worker", diagnostic_level)
    counter = ids()
    clock = Ticker()
    return Harness(
        app=App(telemetry, clock=clock, new_id=lambda: next(counter), log=log, audit_log=audit),
        worker=Worker(telemetry, clock=clock, log=worker_log),
        telemetry=telemetry,
        log=log_capture,
        audit=audit_capture,
        worker_log=worker_capture,
    )


@pytest.fixture
def telemetry() -> Iterator[Telemetry]:
    built = build(service="orders", version="1.4.2", environment="test")
    yield built
    built.shutdown()


@pytest.fixture
def harness(telemetry: Telemetry) -> Harness:
    return make(telemetry)
