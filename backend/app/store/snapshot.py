"""Boot snapshot: a REAL, completed analysis (live data + real model output) captured by `make snapshot` and shipped in
fixtures/seed.db. On an empty database (e.g. a free host with an ephemeral disk) the server installs it so the first
page renders immediately, labelled "Snapshot data", while a live refresh runs in the background."""

from __future__ import annotations

import json
import logging
import shutil
import sqlite3
import time
from pathlib import Path

from sqlalchemy.engine import make_url

from app.config import BACKEND_DIR, REPO_DIR, get_settings
from app.store import db, repo

log = logging.getLogger(__name__)
SEED_DB = REPO_DIR / "fixtures" / "seed.db"
SEED_BASELINE = REPO_DIR / "fixtures" / "seed_baseline.json"
BASELINE = BACKEND_DIR / "data" / "baseline.json"


def has_forecasts() -> bool:
    with db.session_scope() as s:
        return bool(repo.latest_forecasts(s))


def install_if_empty() -> bool:
    """Copy the shipped snapshot into an empty database. Returns True if installed."""
    if not SEED_DB.exists() or has_forecasts():
        return False
    url = make_url(get_settings().database_url)
    if url.get_backend_name() != "sqlite" or not url.database:
        return False
    db.dispose()
    target = Path(url.database)
    target.parent.mkdir(parents=True, exist_ok=True)
    for ext in ("", "-wal", "-shm"):
        Path(str(target) + ext).unlink(missing_ok=True)
    shutil.copyfile(SEED_DB, target)
    if (
        SEED_BASELINE.exists()
    ):  # the baseline was computed from the same prices; stamp it fresh so it is not recomputed on a request
        b = json.loads(SEED_BASELINE.read_text(encoding="utf-8"))
        b["computed_at"] = time.time()
        BASELINE.parent.mkdir(parents=True, exist_ok=True)
        BASELINE.write_text(json.dumps(b), encoding="utf-8")
    db.init_db()
    log.info("installed boot snapshot from %s", SEED_DB)
    return True


def write_snapshot() -> None:
    """Capture the current database as fixtures/seed.db (judge feed items removed; runs labelled `snapshot`)."""
    url = make_url(get_settings().database_url)
    src = Path(url.database or "")
    SEED_DB.parent.mkdir(parents=True, exist_ok=True)
    SEED_DB.unlink(missing_ok=True)
    con = sqlite3.connect(src)
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    con.execute(f"VACUUM INTO '{SEED_DB.as_posix()}'")
    con.close()
    out = sqlite3.connect(SEED_DB)
    out.execute("DELETE FROM feed_items")
    out.execute("UPDATE runs SET kind='snapshot'")
    out.commit()
    out.execute("VACUUM")
    out.close()
    if BASELINE.exists():
        shutil.copyfile(BASELINE, SEED_BASELINE)
    log.info("wrote %s (%d KB)", SEED_DB, SEED_DB.stat().st_size // 1024)
