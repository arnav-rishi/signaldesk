from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from app.risk import manager as rm
from app.risk.manager import Candidate, RiskContext
from app.schemas import TradeTicket

SECT = {
    "HDFCBANK": "Banking",
    "ICICIBANK": "Banking",
    "SBIN": "Banking",
    "TCS": "IT",
    "INFY": "IT",
    "ITC": "FMCG",
    "LT": "Industrials",
    "SUNPHARMA": "Pharma",
    "RELIANCE": "Energy",
    "BHARTIARTL": "Telecom",
}


def ctx(vol: float = 0.01, seed: int = 1) -> RiskContext:
    rng = np.random.default_rng(seed)
    rets = pd.DataFrame(rng.normal(0.0003, vol, (250, len(SECT))), columns=list(SECT))
    return RiskContext(SECT, rets, {t: 1.0 for t in SECT})


def cands(p: float = 0.7, tickers=None) -> list[Candidate]:  # type: ignore[no-untyped-def]
    return [Candidate(t, SECT[t], p, 1.0, 0.012, 100.0) for t in (tickers or SECT)]


def test_position_cap_10() -> None:
    w, _ = rm.size_positions(cands(), ctx())
    assert max(w.values()) <= 0.10 + 1e-9


def test_sector_cap_30() -> None:
    w, _ = rm.size_positions(cands(tickers=["HDFCBANK", "ICICIBANK", "SBIN", "TCS"]), ctx())
    assert max(rm._sector_weights(w, SECT).values()) <= 0.30 + 1e-9


def test_min_cash_5_and_max_8_positions() -> None:
    w, _ = rm.size_positions(cands(), ctx())
    assert 1 - sum(w.values()) >= 0.05 - 1e-9 and len(w) <= 8


def test_only_bullish_names_are_sized() -> None:
    cs = cands(0.4)
    cs[0].p = 0.65
    w, _ = rm.size_positions(cs, ctx())
    assert list(w) == [cs[0].ticker]


def test_all_bearish_goes_to_cash() -> None:
    w, notes = rm.size_positions(cands(0.45), ctx())
    assert w == {} and "cash" in notes[0]


def test_drawdown_enforced_with_wild_returns() -> None:
    c = ctx(vol=0.04)
    w, notes = rm.size_positions(cands(), c)
    assert rm.max_drawdown(w, c.returns) <= 0.12 + 1e-9 and notes


def test_drawdown_arithmetic() -> None:
    r = pd.DataFrame({"A": [0.10, -0.20, 0.05, -0.10]})
    eq = [1.1, 0.88, 0.924, 0.8316]
    expected = (1.1 - 0.8316) / 1.1
    assert rm.max_drawdown({"A": 1.0}, r) == pytest.approx(expected)
    assert rm.max_drawdown({"A": 0.5}, r) == pytest.approx(
        abs(
            min(
                np.cumprod([1 + 0.5 * x for x in r["A"]])
                / np.maximum.accumulate(np.cumprod([1 + 0.5 * x for x in r["A"]]))
                - 1
            )
        )
    )
    assert eq[0] == 1.1


def test_stress_arithmetic() -> None:
    c = RiskContext(
        {"HDFCBANK": "Banking", "TCS": "IT"},
        pd.DataFrame({"HDFCBANK": [0.0], "TCS": [0.0]}),
        {"HDFCBANK": 1.2, "TCS": 0.8},
    )
    w = {"HDFCBANK": 0.10, "TCS": 0.10}
    s = {x.name: x.impact_pct for x in rm.stress_tests(w, c)}
    assert s["NIFTY -10%"] == pytest.approx(0.10 * 1.2 * -10 + 0.10 * 0.8 * -10)
    assert s["Repo rate +50 bps"] == pytest.approx(0.10 * -2.0 + 0.10 * -0.5)
    assert s["INR -3% vs USD"] == pytest.approx(0.10 * -0.5 + 0.10 * 2.4)
    assert s["Banks -15%"] == pytest.approx(0.10 * -15 + 0.10 * 0.25 * 0.8 * -15 * 0.5)
    assert all(x.assumption for x in rm.stress_tests(w, c))


def test_meter_states() -> None:
    c = ctx()
    ok = {t: 0.05 for t in ["HDFCBANK", "TCS", "ITC", "LT"]}
    assert {m.name: m.state for m in rm.limit_meters(ok, c)}["Largest position"] == "pass"
    warn = {"HDFCBANK": 0.09}
    assert {m.name: m.state for m in rm.limit_meters(warn, c)}["Largest position"] == "warn"
    fail = {"HDFCBANK": 0.12}
    assert {m.name: m.state for m in rm.limit_meters(fail, c)}["Largest position"] == "fail"
    nocash = {t: 0.1 for t in list(SECT)}
    assert {m.name: m.state for m in rm.limit_meters(nocash, c)}["Cash (minimum)"] == "fail"


def test_trade_ticket_checks() -> None:
    c = ctx()
    w = {"HDFCBANK": 0.08, "TCS": 0.06}
    assert rm.check_trade(TradeTicket(ticker="HDFCBANK", action="add", weight_pct=1.5), w, c).allowed
    bad = rm.check_trade(TradeTicket(ticker="HDFCBANK", action="add", weight_pct=5), w, c)
    assert not bad.allowed and any("Largest position" in r for r in bad.reasons)
    over = rm.check_trade(TradeTicket(ticker="TCS", action="reduce", weight_pct=9), w, c)
    assert not over.allowed
    assert not rm.check_trade(TradeTicket(ticker="ZZZ", action="add", weight_pct=1), w, c).allowed


def test_infeasible_inputs() -> None:
    c = ctx()
    c.limits["cash"] = 1.2
    with pytest.raises(ValueError):
        rm.size_positions(cands(), c)
    c2 = ctx()
    c2.limits["sector"] = 0.0  # nothing can be held in any sector -> everything stays cash
    w, _ = rm.size_positions(cands(), c2)
    assert sum(w.values()) == pytest.approx(0.0, abs=1e-9)


def test_qty_rounding_down() -> None:
    assert rm.weights_to_qty({"TCS": 0.1}, {"TCS": 3333.0}, 1_000_000) == {"TCS": 30}
