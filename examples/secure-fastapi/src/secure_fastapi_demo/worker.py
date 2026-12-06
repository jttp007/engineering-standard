"""One-shot worker for the local example's durable SQLite job table."""

from __future__ import annotations

import json
import logging
import secrets
import time
from pathlib import Path

from secure_fastapi_demo.database import connection

LOGGER = logging.getLogger("secure_fastapi_demo.worker")


def process_next_job(database_path: str | Path) -> int | None:
    """Complete one queued demo job; return its ID, or None if the queue is empty.

    The SQLite write transaction serializes this small local demonstration. A production
    worker should use the selected queue's lease/visibility and retry semantics instead.
    """
    with connection(database_path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT id, title, trace_id FROM jobs WHERE status = 'queued' ORDER BY id LIMIT 1"
        ).fetchone()
        if row is None:
            return None

        result = {"message": f"Processed {row['title']}", "job_id": row["id"]}
        conn.execute(
            "UPDATE jobs SET status = 'succeeded', result_json = ?, updated_at = ? "
            "WHERE id = ? AND status = 'queued'",
            (
                json.dumps(result, separators=(",", ":"), sort_keys=True),
                int(time.time()),
                row["id"],
            ),
        )

    LOGGER.info(
        json.dumps(
            {
                "event": "job.completed",
                "job_id": row["id"],
                "trace_id": row["trace_id"],
                "span_id": secrets.token_hex(8),
                "outcome": "succeeded",
            },
            separators=(",", ":"),
            sort_keys=True,
        )
    )
    return row["id"]
