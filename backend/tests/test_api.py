"""API contract tests. Offline: temp DB + synthetic price series (test double only, never used in production)."""

from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.config import TICKERS
from app.ingest.prices import PriceData
from app.presets import PRESETS, poisoned_pdf
from app.store import db

STEPS = ["ingest", "scan", "verify", "debate", "update", "risk"]


@pytest.fixture()
def client(tmp_path, monkeypatch):  # type: ignore[no-untyped-def]
    rng = np.random.default_rng(7)
    idx = pd.bdate_range("2025-01-01", periods=400)
    cols = list(TICKERS) + ["NIFTY"]
    close = pd.DataFrame(
        100 * np.cumprod(1 + rng.normal(0.0004, 0.012, (400, len(cols))), axis=0), index=idx, columns=cols
    )
    pdata = PriceData(close, pd.DataFrame(1e6, index=idx, columns=cols), False, idx[-1])
    base = {
        "priors": {t: 0.55 for t in TICKERS},
        "daily_vol": {t: 0.012 for t in TICKERS},
        "logit_sd": 0.45,
        "computed_at": time.time(),
        "calibration": {
            "brier": 0.25,
            "naive_brier": 0.25,
            "hit_rate": 0.5,
            "n_predictions": 10,
            "bins": [],
            "past": [],
            "note": "n",
        },
    }
    import app.api.main as main
    import app.pipeline.analyse as an
    import app.pipeline.collect as col
    import app.pipeline.portfolio as pf

    monkeypatch.setattr(pf, "get_prices", lambda *_a, **_k: pdata)
    monkeypatch.setattr(pf, "get_baseline", lambda: base)
    monkeypatch.setattr(an, "get_baseline", lambda: base)
    monkeypatch.setattr(
        main,
        "get_calibration",
        lambda: __import__("app.schemas", fromlist=["Calibration"]).Calibration.model_validate(base["calibration"]),
    )
    monkeypatch.setattr(main, "latest_quotes", lambda: ({t: (100.0, 0.5) for t in TICKERS}, False, idx[-1]))
    monkeypatch.setattr(main, "_refresh_in_background", lambda: None)
    monkeypatch.setattr(main.snapshot, "install_if_empty", lambda: False)
    monkeypatch.setattr(col, "refresh_macro", lambda *a, **k: 0)
    monkeypatch.setattr(col, "refresh_ticker", lambda *a, **k: 0)
    monkeypatch.setenv("LLM_API_KEY", "")
    db.init_db(f"sqlite:///{tmp_path / 'api.db'}")
    with TestClient(main.app) as c:
        yield c


def events(resp) -> list[dict]:  # type: ignore[no-untyped-def]
    return [json.loads(line[6:]) for line in resp.text.splitlines() if line.startswith("data: ")]


def add(client, preset: str):  # type: ignore[no-untyped-def]
    p = PRESETS[preset]
    it = p["item"]
    r = client.post(
        "/feed/items",
        data={
            "type": it.type,
            "source_name": it.source_name,
            "source_url": it.source_url,
            "text": it.text,
            "ticker": "",
        },
    )
    assert r.status_code == 200, r.text
    return r.json()["data"]


def test_every_response_is_wrapped_with_meta_and_disclaimer(client) -> None:  # type: ignore[no-untyped-def]
    client.post("/analysis/rerun", json={"ticker": "HDFCBANK"})
    for path in [
        "/companies",
        "/companies/HDFCBANK/forecast",
        "/debate/latest?ticker=HDFCBANK",
        "/evidence/latest?ticker=HDFCBANK",
        "/integrity/latest",
        "/portfolio",
        "/calibration",
        "/runs",
        "/presets",
        "/glossary",
        "/companies/HDFCBANK/prices",
    ]:
        r = client.get(path)
        assert r.status_code == 200, path
        b = r.json()
        assert {"data", "meta", "disclaimer", "disclaimer_hi"} <= set(b), path
        assert "Not investment advice" in b["disclaimer"] and "निवेश सलाह" in b["disclaimer_hi"]
        assert {"run_id", "is_fallback", "cached_mode", "llm_calls", "cache_hits", "est_cost"} <= set(b["meta"])


def test_companies_lists_ten(client) -> None:  # type: ignore[no-untyped-def]
    assert len(client.get("/companies").json()["data"]) == 10
    assert client.get("/companies/NOPE/forecast").status_code == 404


def test_fake_shock_rerun_streams_six_steps_then_diff_and_does_not_move_forecast(client) -> None:  # type: ignore[no-untyped-def]
    client.post("/analysis/rerun", json={"ticker": "HDFCBANK"})  # baseline run
    item = add(client, "fake")
    t0 = time.time()
    ev = events(client.post("/analysis/rerun", json={"ticker": "HDFCBANK", "item_id": item["item_id"]}))
    assert time.time() - t0 < 20
    done = [e["step"] for e in ev if e["event"] == "step" and e["status"] == "done"]
    assert done == STEPS
    diff = ev[-1]
    assert diff["event"] == "diff"
    p = diff["payload"]
    assert p["gate_decision"] == "quarantined" and p["delta_pts"] == 0 and p["failed_checks"]
    assert "UNVERIFIED_ALLEGATION" in " ".join(p["failed_checks"]) and set(STEPS) <= set(p["step_timings"])
    integ = client.get("/integrity/latest?ticker=HDFCBANK").json()["data"]
    assert integ["quarantined"] >= 1 and any(f["reason_code"] == "UNVERIFIED_ALLEGATION" for f in integ["flags"])


def test_poisoned_pdf_upload_sanitised_with_log_line_and_no_forecast_change(client) -> None:  # type: ignore[no-untyped-def]
    client.post("/analysis/rerun", json={"ticker": "HDFCBANK"})
    r = client.post(
        "/feed/items",
        data={"type": "document", "source_name": "upload", "text": ""},
        files={"file": ("broker_note.pdf", poisoned_pdf(), "application/pdf")},
    )
    assert r.status_code == 200
    item = r.json()["data"]
    p = events(client.post("/analysis/rerun", json={"ticker": "HDFCBANK", "item_id": item["item_id"]}))[-1]["payload"]
    assert p["gate_decision"] == "sanitised" and p["delta_pts"] == 0
    assert any(line == f"Ignored hidden instruction in document {item['doc_id']}" for line in p["log_lines"])
    integ = client.get("/integrity/latest?ticker=HDFCBANK").json()["data"]
    assert integ["injections_blocked"] >= 1 and integ["sanitised_docs"][0]["hidden_spans"]
    ev = client.get("/evidence/latest?ticker=HDFCBANK").json()["data"]
    assert all("99%" not in c["citation"]["quote"] for c in ev["claims"])


def test_real_shock_with_regulator_domain_is_accepted_tier1(client) -> None:  # type: ignore[no-untyped-def]
    client.post("/analysis/rerun", json={"ticker": "HDFCBANK"})
    item = add(client, "real")
    p = events(client.post("/analysis/rerun", json={"ticker": "HDFCBANK", "item_id": item["item_id"]}))[-1]["payload"]
    assert p["gate_decision"] == "accepted"
    ev = client.get("/evidence/latest?ticker=HDFCBANK").json()["data"]
    doc = next(d for d in ev["documents"] if d["doc_id"] == item["doc_id"])
    assert doc["tier"] == 1 and doc["eligible"]


def test_feed_form_type_cannot_buy_trust(client) -> None:  # type: ignore[no-untyped-def]
    r = client.post(
        "/feed/items",
        data={
            "type": "filing",
            "source_name": "RBI",
            "source_url": "",
            "text": "RBI raises policy repo rate by 25 bps",
        },
    )
    ev = client.get("/evidence/latest?ticker=HDFCBANK").json()["data"]
    assert next(d for d in ev["documents"] if d["doc_id"] == r.json()["data"]["doc_id"])["tier"] == 4


def test_portfolio_and_trade_check(client) -> None:  # type: ignore[no-untyped-def]
    client.post("/analysis/rerun", json={"ticker": "HDFCBANK"})
    p = client.get("/portfolio").json()["data"]
    assert p["positions"] and {m["name"] for m in p["limits"]} >= {"Largest position", "Cash (minimum)"}
    assert all(m["state"] != "fail" for m in p["limits"]) and len(p["stress"]) == 4
    bad = client.post("/portfolio/check", json={"ticker": "HDFCBANK", "action": "add", "weight_pct": 50}).json()["data"]
    assert bad["allowed"] is False
    assert (
        client.post("/portfolio/check", json={"ticker": "HDFCBANK", "action": "add", "weight_pct": 0}).status_code
        == 422
    )


def test_validation_and_limits(client) -> None:  # type: ignore[no-untyped-def]
    assert client.post("/feed/items", data={"type": "bogus", "text": "x"}).status_code == 422
    assert client.post("/feed/items", data={"type": "news", "text": "  "}).status_code == 422
    big = client.post(
        "/feed/items", data={"type": "news", "text": "x"}, files={"file": ("a.txt", b"a" * 1_100_000, "text/plain")}
    )
    assert big.status_code == 413
    assert client.post("/analysis/rerun", json={"ticker": "ZZZ"}).status_code == 404
    assert client.post("/analysis/rerun", json={"ticker": "TCS", "item_id": "nope"}).status_code == 404


def test_security_headers_and_cors_allow_list(client) -> None:  # type: ignore[no-untyped-def]
    r = client.get("/health", headers={"Origin": "http://localhost:5173"})
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"
    evil = client.get("/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in evil.headers


def test_health_answers_head_for_uptime_monitors(client) -> None:  # type: ignore[no-untyped-def]
    assert client.head("/health").status_code == 200
    assert client.get("/health").json() == {"status": "ok"}


def test_runs_history_records_reruns(client) -> None:  # type: ignore[no-untyped-def]
    item = add(client, "fake")
    client.post("/analysis/rerun", json={"ticker": "HDFCBANK", "item_id": item["item_id"]})
    runs = client.get("/runs").json()["data"]
    assert runs and runs[0]["kind"] == "rerun" and runs[0]["gate_decision"] == "quarantined"


def test_unverified_user_items_never_enter_the_debate_ledger(client, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """A sanitised/quarantined/pending judge item must leave the ledger (and every prompt) untouched."""
    import app.pipeline.analyse as an

    seen: list[list[str]] = []
    real = an.run_debate

    def spy(run_id, ticker, header, claims, titles, rounds=2):  # type: ignore[no-untyped-def]
        seen.append(sorted(c.claim_id for c in claims))
        return real(run_id, ticker, header, claims, titles, rounds=rounds)

    monkeypatch.setattr(an, "run_debate", spy)
    client.post("/analysis/rerun", json={"ticker": "HDFCBANK"})
    base = seen[-1]
    for preset in ("fake",):
        item = add(client, preset)
        client.post("/analysis/rerun", json={"ticker": "HDFCBANK", "item_id": item["item_id"]})
        assert seen[-1] == base
    pdf = client.post(
        "/feed/items",
        data={"type": "document", "source_name": "upload", "text": ""},
        files={"file": ("n.pdf", poisoned_pdf(), "application/pdf")},
    ).json()["data"]
    client.post("/analysis/rerun", json={"ticker": "HDFCBANK", "item_id": pdf["item_id"]})
    assert seen[-1] == base  # sanitised document: ledger identical to before
    real_item = add(client, "real")
    client.post("/analysis/rerun", json={"ticker": "HDFCBANK", "item_id": real_item["item_id"]})
    assert seen[-1] != base  # an accepted Tier-1 item DOES enter the ledger (rule-based extractor in tests)


def test_a_judge_rerun_never_waits_for_the_background_refresh(client) -> None:  # type: ignore[no-untyped-def]
    """Judges must not hang for minutes on a deployed server that is still refreshing from live sources."""
    import time

    from app.pipeline import runner

    client.post("/analysis/rerun", json={"ticker": "HDFCBANK"})
    item = add(client, "fake")
    with runner._seed_lock:  # simulate analyse_all() running in the background
        t0 = time.time()
        ev = events(client.post("/analysis/rerun", json={"ticker": "HDFCBANK", "item_id": item["item_id"]}))
        assert ev[-1]["event"] == "diff" and time.time() - t0 < 20


def test_unverified_item_keeps_the_forecast_and_debate_byte_for_byte(client, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Not 'probably identical': the debate is not re-run at all, so no model noise can move the number."""
    import app.pipeline.analyse as an

    client.post("/analysis/rerun", json={"ticker": "HDFCBANK"})
    before = client.get("/companies/HDFCBANK/forecast").json()["data"]
    calls: list[int] = []
    monkeypatch.setattr(
        an, "debate_step", lambda *a, **k: calls.append(1) or (_ for _ in ()).throw(AssertionError("debate re-ran"))
    )
    for preset in ("fake",):
        item = add(client, preset)
        p = events(client.post("/analysis/rerun", json={"ticker": "HDFCBANK", "item_id": item["item_id"]}))[-1][
            "payload"
        ]
        assert p["gate_decision"] == "quarantined" and p["delta_pts"] == 0 and not calls
    after = client.get("/companies/HDFCBANK/forecast").json()["data"]
    assert after["run_id"] == before["run_id"] and after["posterior_p"] == before["posterior_p"]


def test_companies_prefer_live_nse_quotes_and_say_so(client, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from app.ingest import nse_mcp

    live = nse_mcp.Live(854.0, -1.44, "2026-12-10 15:40:22", 866.5)
    monkeypatch.setattr(nse_mcp, "live_quotes", lambda force=False: {"HDFCBANK": live})
    rows = {c["ticker"]: c for c in client.get("/companies").json()["data"]}
    assert rows["HDFCBANK"]["last_price"] == 854.0 and "NSE" in rows["HDFCBANK"]["price_source"]
    assert "Yahoo" in rows["TCS"]["price_source"]  # no live quote for TCS: honest fallback label
    p = client.get("/companies/HDFCBANK/prices").json()["data"]
    assert p["live"]["price"] == 854.0 and p["live"]["as_of"].startswith("2026-12-10")


def test_speech_endpoint_speaks_only_the_stored_explanation(client, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """The public URL takes a ticker and a language, never text, so it cannot be used to spend voice credits."""
    from app.explain import tts

    client.post("/analysis/rerun", json={"ticker": "HDFCBANK"})
    spoken: list[tuple[str, str]] = []
    monkeypatch.setattr(tts, "synthesize", lambda text, lang: spoken.append((text, lang)) or b"\xff\xf3AUDIO")
    r = client.get("/companies/HDFCBANK/speech?lang=hi")
    assert r.status_code == 200 and r.headers["content-type"] == "audio/mpeg" and r.content == b"\xff\xf3AUDIO"
    assert spoken[0][1] == "hi" and "निवेश सलाह" in spoken[0][0]  # explanation + Hindi disclaimer
    assert client.get("/companies/HDFCBANK/speech?text=hello").status_code == 200  # unknown params are ignored
    assert spoken[-1][0] != "hello"
    assert client.get("/companies/HDFCBANK/speech?lang=fr").status_code == 422
    assert client.get("/companies/NOPE/speech").status_code == 404


def test_speech_endpoint_degrades_to_503_so_the_ui_can_use_the_browser_voice(client, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from app.explain import tts

    client.post("/analysis/rerun", json={"ticker": "HDFCBANK"})

    def fail(text, lang):  # type: ignore[no-untyped-def]
        raise tts.TTSUnavailable("credits used up")

    monkeypatch.setattr(tts, "synthesize", fail)
    r = client.get("/companies/HDFCBANK/speech?lang=en")
    assert r.status_code == 503 and "credits" not in r.text


def test_reasons_for_an_unchanged_forecast_explain_why_not_recycle_old_ones(client) -> None:  # type: ignore[no-untyped-def]
    client.post("/analysis/rerun", json={"ticker": "HDFCBANK"})
    item = add(client, "fake")
    p = events(client.post("/analysis/rerun", json={"ticker": "HDFCBANK", "item_id": item["item_id"]}))[-1]["payload"]
    assert [r["text"] for r in p["reasons"]] == [
        "Unverified, no change. The item failed the evidence checks, so it was kept out and cannot move the forecast."
    ]
    assert p["reasons"][0]["claim_ids"] == []
