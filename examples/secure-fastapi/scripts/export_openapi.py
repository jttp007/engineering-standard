"""Regenerate the checked-in OpenAPI contract without leaving a demo database."""

from __future__ import annotations

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

CONTRACT_PATH = Path(__file__).resolve().parents[1] / "openapi.json"


def main() -> None:
    with TemporaryDirectory(prefix="secure-fastapi-openapi-") as temporary_directory:
        previous_database = os.environ.get("ENGINEERING_STANDARD_DB")
        previous_webhook_secret = os.environ.pop("ENGINEERING_STANDARD_WEBHOOK_SECRET", None)
        os.environ["ENGINEERING_STANDARD_DB"] = str(Path(temporary_directory) / "default.sqlite3")
        try:
            from secure_fastapi_demo.app import create_app

            app = create_app(Path(temporary_directory) / "contract.sqlite3")
            contract = app.openapi()
        finally:
            if previous_database is None:
                os.environ.pop("ENGINEERING_STANDARD_DB", None)
            else:
                os.environ["ENGINEERING_STANDARD_DB"] = previous_database
            if previous_webhook_secret is not None:
                os.environ["ENGINEERING_STANDARD_WEBHOOK_SECRET"] = previous_webhook_secret
    CONTRACT_PATH.write_text(json.dumps(contract, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
