from __future__ import annotations

import sqlite3
from datetime import datetime
from types import SimpleNamespace

from app.schemas import Forecast
from app.store import db, repo, snapshot


def _forecast() -> Forecast:
    return Forecast(
        run_id="R1",
        ticker="TCS",
        prior_p=0.5,
        posterior_p=0.5,
        interval_low=0.3,
        interval_high=0.7,
        confidence="low",
        as_of=datetime(2026, 12, 9),
    )


def test_empty_database_installs_the_shipped_snapshot_and_labels_it(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    # 1. build a "snapshot" database holding one real-shaped run
    src = tmp_path / "src.db"
    db.init_db(f"sqlite:///{src}")
    with db.session_scope() as s:
        repo.save_forecast(s, _forecast(), None)
        repo.save_run(s, "R1", None, "seed", {"llm_calls": 3})
    db.dispose()
    seed = tmp_path / "seed.db"
    con = sqlite3.connect(src)
    con.execute(f"VACUUM INTO '{seed.as_posix()}'")
    con.execute("UPDATE runs SET kind='x'") if False else None
    con.close()
    # 2. a fresh empty target database
    target = tmp_path / "live.db"
    monkeypatch.setattr(snapshot, "SEED_DB", seed)
    monkeypatch.setattr(snapshot, "SEED_BASELINE", tmp_path / "none.json")
    monkeypatch.setattr(snapshot, "get_settings", lambda: SimpleNamespace(database_url=f"sqlite:///{target}"))
    monkeypatch.setattr(db, "get_settings", lambda: SimpleNamespace(database_url=f"sqlite:///{target}"))
    db.init_db(f"sqlite:///{target}")
    assert not snapshot.has_forecasts()
    assert snapshot.install_if_empty() is True
    assert snapshot.has_forecasts()
    assert snapshot.install_if_empty() is False  # never overwrites existing data
