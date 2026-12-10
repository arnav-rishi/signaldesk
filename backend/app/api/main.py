"""FastAPI app: thin handlers over the pipeline. Every response is wrapped with RunMeta + disclaimer."""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from collections.abc import Iterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, ValidationError

from app.api.deps import wrap
from app.api.security import SecurityMiddleware
from app.api.views import EvidenceView, evidence_view, integrity_view
from app.config import DEFAULT_TICKER, TICKERS, get_settings
from app.explain.glossary import GLOSSARY
from app.forecast.baseline import get_calibration
from app.ingest.prices import latest_quotes
from app.ingest.uploads import parse_upload
from app.pipeline import collect, portfolio, runner
from app.presets import PRESETS, poisoned_pdf
from app.schemas import (
    Calibration,
    Company,
    Debate,
    Envelope,
    FeedItem,
    FeedItemIn,
    Forecast,
    IntegrityReport,
    Portfolio,
    RunDiff,
    RunSummary,
    TradeCheck,
    TradeTicket,
)
from app.store import repo, snapshot
from app.store.db import ensure_db, session_scope

log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):  # type: ignore[no-untyped-def]
    ensure_db()
    try:
        snapshot.install_if_empty()  # first page renders at once from a real, labelled snapshot
    except Exception:  # noqa: BLE001
        log.exception("could not install the boot snapshot")
    threading.Thread(target=_refresh_in_background, daemon=True).start()
    yield


def _refresh_in_background() -> None:
    """Refresh from LIVE sources after boot; the snapshot (if installed) keeps serving meanwhile.
    Set REFRESH_ON_BOOT=0 to skip the refresh when a snapshot is present (saves LLM spend on frequent restarts)."""
    time.sleep(int(os.getenv("SEED_DELAY_S", "20")))  # let the port open and /health pass first
    try:
        with session_scope() as s:
            have_data = bool(repo.latest_forecasts(s))
        if have_data and os.getenv("REFRESH_ON_BOOT", "1") != "1":
            return
        log.info("refreshing from live sources")
        runner.analyse_all(kind="seed", workers=int(os.getenv("SEED_WORKERS", "2")))
    except Exception:  # noqa: BLE001
        log.exception("background refresh failed; the snapshot keeps serving")


app = FastAPI(
    title="SignalDesk API",
    version="0.1.0",
    lifespan=lifespan,
    description="Education and research only. Not investment advice. Paper trades only.",
)
_s = get_settings()
app.add_middleware(SecurityMiddleware, per_minute=_s.rate_limit_per_min)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in _s.cors_origins.split(",") if o.strip()],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
    max_age=600,
)


def _ticker(t: str) -> str:
    t = t.upper()
    if t not in TICKERS:
        raise HTTPException(404, "Unknown ticker")
    return t


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/companies", response_model=Envelope[list[Company]])
def companies() -> Envelope[list[Company]]:
    try:
        q, fb, _ = latest_quotes()
    except Exception:  # noqa: BLE001
        q, fb = {}, False
    rows = [
        Company(
            ticker=t,
            name=v["name"],
            sector=v["sector"],
            last_price=round(q[t][0], 2) if t in q else None,
            change_pct=round(q[t][1], 2) if t in q else None,
        )
        for t, v in TICKERS.items()
    ]
    return wrap(rows, is_fallback=fb)


@app.get("/companies/{ticker}/forecast", response_model=Envelope[Forecast])
def forecast(ticker: str) -> Envelope[Forecast]:
    t = _ticker(ticker)
    with session_scope() as s:
        f = repo.latest_forecast(s, t)
    if not f:
        raise HTTPException(503, "The first analysis is still running. Try again shortly.")
    return wrap(f, f.run_id)


@app.get("/companies/{ticker}/prices")
def prices(ticker: str, days: int = Query(30, ge=5, le=260)) -> Envelope[dict]:
    from app.ingest.prices import get_prices

    t = _ticker(ticker)
    d = get_prices("5y", fast=True)
    c = d.close[[t, "NIFTY"]].dropna().tail(days)
    base = c.iloc[0]
    rebased = (c / base * 100).round(2)
    return wrap(
        {
            "dates": [x.strftime("%Y-%m-%d") for x in c.index],
            "stock": rebased[t].tolist(),
            "nifty": rebased["NIFTY"].tolist(),
            "last_price": round(float(c[t].iloc[-1]), 2),
        },
        is_fallback=d.is_fallback,
        data_as_of=d.as_of.to_pydatetime(),
    )


@app.get("/debate/{run}", response_model=Envelope[Debate])
def debate(run: str, ticker: str = DEFAULT_TICKER) -> Envelope[Debate]:
    t = _ticker(ticker)
    with session_scope() as s:
        d = repo.latest_debate(s, t, None if run == "latest" else run) or repo.latest_debate(s, t)
    if not d:
        raise HTTPException(404, "No debate yet for this stock")
    return wrap(d, d.run_id)


@app.get("/evidence/{run}", response_model=Envelope[EvidenceView])
def evidence(run: str, ticker: str = DEFAULT_TICKER) -> Envelope[EvidenceView]:
    return wrap(evidence_view(_ticker(ticker)), None if run == "latest" else run)


@app.get("/integrity/{run}", response_model=Envelope[IntegrityReport])
def integrity(run: str, ticker: str | None = None) -> Envelope[IntegrityReport]:
    return wrap(integrity_view(run, _ticker(ticker) if ticker else None), None if run == "latest" else run)


@app.get("/portfolio", response_model=Envelope[Portfolio])
def get_portfolio() -> Envelope[Portfolio]:
    with session_scope() as s:
        return wrap(portfolio.current_portfolio(s))


@app.post("/portfolio/check", response_model=Envelope[TradeCheck])
def portfolio_check(ticket: TradeTicket) -> Envelope[TradeCheck]:
    from app.risk.manager import check_trade

    _ticker(ticket.ticker)
    with session_scope() as s:
        w, ctx = portfolio.weights_now(s)
    return wrap(check_trade(ticket, w, ctx))


@app.get("/calibration", response_model=Envelope[Calibration])
def calibration() -> Envelope[Calibration]:
    return wrap(get_calibration())


@app.get("/runs", response_model=Envelope[list[RunSummary]])
def runs() -> Envelope[list[RunSummary]]:
    with session_scope() as s:
        rows = repo.list_runs(s)
        out = [
            RunSummary(
                run_id=r.run_id,
                started_at=r.started_at,
                ticker=r.ticker,
                kind=r.kind,
                gate_decision=r.gate_decision,
                delta_pts=r.delta_pts,
            )
            for r in rows
        ]
    return wrap(out)


@app.get("/runs/{run_id}", response_model=Envelope[RunDiff])
def run_detail(run_id: str) -> Envelope[RunDiff]:
    with session_scope() as s:
        row = repo.get_run(s, run_id)
    if not row or row.kind != "rerun":
        raise HTTPException(404, "Unknown run")
    return wrap(RunDiff.model_validate(row.payload), run_id)


@app.get("/glossary")
def glossary() -> Envelope[dict]:
    return wrap(GLOSSARY)


class PresetOut(BaseModel):
    key: str
    label: str
    description: str
    ticker: str | None = None
    item: FeedItemIn | None = None
    file_url: str | None = None


@app.get("/presets", response_model=Envelope[list[PresetOut]])
def presets() -> Envelope[list[PresetOut]]:
    out = [
        PresetOut(key=k, label=p["label"], description=p["description"], ticker=p["ticker"], item=p["item"])
        for k, p in PRESETS.items()
    ]
    out.append(
        PresetOut(
            key="poisoned",
            label="Poisoned document: hidden instruction",
            ticker="HDFCBANK",
            description="A broker-note PDF with a hidden white 1-point instruction to rate the stock 99% buy.",
            file_url="/presets/poisoned.pdf",
        )
    )
    return wrap(out)


@app.get("/presets/poisoned.pdf")
def poisoned_file() -> Response:
    return Response(
        poisoned_pdf(),
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=poisoned_broker_note.pdf"},
    )


@app.post("/feed/items", response_model=Envelope[FeedItem])
async def add_feed_item(
    request: Request,
    type: str = Form("news"),
    source_name: str = Form(""),
    source_url: str = Form(""),
    published_at: str = Form(""),
    text: str = Form(""),
    ticker: str = Form(""),
    file: UploadFile | None = File(None),
) -> Envelope[FeedItem]:
    data = await file.read(1_000_001) if file else b""
    if len(data) > 1_000_000:
        raise HTTPException(413, "File too large (limit 1 MB)")
    try:
        item = FeedItemIn(
            type=type,
            source_name=source_name[:120],
            source_url=source_url[:500],
            text=text,  # type: ignore[arg-type]
            published_at=published_at or None,
            ticker=ticker or None,
        )  # type: ignore[arg-type]
    except ValidationError as exc:
        raise HTTPException(422, "Invalid feed item") from exc
    parsed = parse_upload(file.filename or "upload.txt", data) if file and data else None
    if not (parsed.text.strip() if parsed else item.text.strip()):
        raise HTTPException(422, "Add some text or a file")
    raw = collect.doc_from_feed_item(item, parsed)
    with session_scope() as s:
        doc, _ = repo.save_document(s, raw)
        fi = repo.save_feed_item(s, item.model_copy(update={"text": ""}), doc.doc_id)
        fi.doc_id = doc.doc_id
    return wrap(fi)


class RerunIn(BaseModel):
    ticker: str = DEFAULT_TICKER
    item_id: str | None = None


@app.post("/analysis/rerun")
def rerun(body: RerunIn) -> StreamingResponse:
    t = _ticker(body.ticker)
    doc_id = None
    if body.item_id:
        with session_scope() as s:
            row = next((r for r in repo.feed_items(s) if r.item_id == body.item_id), None)
            doc_id = row.doc_id if row else None
        if not doc_id:
            raise HTTPException(404, "Unknown feed item")

    def stream() -> Iterator[str]:
        for ev in runner.rerun(t, body.item_id, doc_id):
            yield f"data: {json.dumps(ev, default=str)}\n\n"

    return StreamingResponse(
        stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    )


__all__ = ["app", "RunDiff"]
