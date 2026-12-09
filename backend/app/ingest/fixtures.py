"""Labelled snapshot fixtures. They are written ONLY from successful live fetches and read ONLY when a
live source fails; anything served from them carries is_fallback=true (CLAUDE.md rule 7)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.config import REPO_DIR

FIXTURE_DIR = REPO_DIR / "fixtures"


def save_snapshot(name: str, payload: Any) -> None:
    FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
    body = {"snapshot": name, "fetched_at": datetime.now(UTC).isoformat(), "payload": payload}
    (FIXTURE_DIR / f"{name}.json").write_text(json.dumps(body, default=str), encoding="utf-8")


def load_snapshot(name: str) -> tuple[Any, datetime] | None:
    path: Path = FIXTURE_DIR / f"{name}.json"
    if not path.exists():
        return None
    body = json.loads(path.read_text(encoding="utf-8"))
    return body["payload"], datetime.fromisoformat(body["fetched_at"]).replace(tzinfo=None)
