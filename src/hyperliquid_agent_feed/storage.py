from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def utc_ms() -> int:
    return int(datetime.now(UTC).timestamp() * 1000)


def utc_date() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%d")


def json_default(value: Any) -> str:
    return str(value)


def append_jsonl(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, default=json_default, separators=(",", ":"), sort_keys=True))
        fh.write("\n")


def dated_path(root: Path, filename: str) -> Path:
    return root / f"date={utc_date()}" / filename
