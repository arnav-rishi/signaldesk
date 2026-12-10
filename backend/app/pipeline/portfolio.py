"""Pipeline stage 6: size the paper portfolio from the latest forecasts and enforce limits in code."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.config import TICKERS, get_settings
from app.forecast.baseline import get_baseline
from app.ingest import nse_mcp
from app.ingest.prices import get_prices
from app.risk import manager as rm
from app.schemas import Forecast, Portfolio, Position
from app.store import repo


def risk_context() -> tuple[rm.RiskContext, dict[str, float]]:
    d = get_prices("5y", fast=True)
    rets = d.close.pct_change().tail(252).drop(columns=["NIFTY"], errors="ignore")
    betas = rm.compute_betas(rets, d.close["NIFTY"].pct_change().tail(252))
    s = get_settings()
    ctx = rm.RiskContext(
        {t: v["sector"] for t, v in TICKERS.items()},
        rets,
        betas,
        {"pos": s.max_position, "sector": s.max_sector, "cash": s.min_cash, "dd": s.max_drawdown},
    )
    return ctx, {t: float(d.close[t].iloc[-1]) for t in TICKERS if t in d.close}


def rebalance(s: Session, forecasts: dict[str, Forecast]) -> tuple[dict[str, float], list[str]]:
    ctx, prices = risk_context()
    vols = get_baseline()["daily_vol"]
    cands = [
        rm.Candidate(t, TICKERS[t]["sector"], f.posterior_p, rm.conf_score(f.confidence), vols.get(t, 0.015), prices[t])
        for t, f in forecasts.items()
        if t in prices
    ]
    weights, notes = rm.size_positions(cands, ctx)
    qty = rm.weights_to_qty(weights, prices, get_settings().paper_capital)
    old = {p.ticker: p for p in repo.get_positions(s)}
    rows = [(t, q, old[t].entry_price if t in old else prices[t]) for t, q in qty.items() if q > 0]
    repo.replace_positions(s, rows)
    return weights, notes


def current_portfolio(s: Session, notes: list[str] | None = None) -> Portfolio:
    ctx, prices = risk_context()
    capital = get_settings().paper_capital
    rows = repo.get_positions(s)
    weights = {r.ticker: r.qty * prices[r.ticker] / capital for r in rows if r.ticker in prices}
    live = nse_mcp.live_quotes()  # mark positions to NSE's live price when available (sizing/weights stay on closes)
    mark = {t: (live[t].price if t in live else prices[t]) for t in prices}
    positions = [
        Position(
            ticker=r.ticker,
            sector=TICKERS[r.ticker]["sector"],
            qty=r.qty,
            weight=round(weights[r.ticker], 4),
            entry_price=round(r.entry_price, 2),
            last_price=round(mark[r.ticker], 2),
            pnl_pct=round((mark[r.ticker] / r.entry_price - 1) * 100, 2),
        )
        for r in rows
        if r.ticker in prices
    ]
    positions.sort(key=lambda p: -p.weight)
    return Portfolio(
        positions=positions,
        cash_weight=round(1 - sum(weights.values()), 4),
        limits=rm.limit_meters(weights, ctx),
        stress=rm.stress_tests(weights, ctx),
        capital=capital,
        sizing_notes=notes or [],
    )


def weights_now(s: Session) -> tuple[dict[str, float], rm.RiskContext]:
    ctx, prices = risk_context()
    capital = get_settings().paper_capital
    return {r.ticker: r.qty * prices[r.ticker] / capital for r in repo.get_positions(s) if r.ticker in prices}, ctx
