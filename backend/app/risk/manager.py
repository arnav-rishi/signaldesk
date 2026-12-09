"""Risk manager: deterministic, pure Python. Limits are enforced here, never by an LLM.

max position 10% | max sector 30% | min cash 5% | max historical drawdown 12% (1y, static weights)
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from app.schemas import RiskLimit, StressScenario, TradeCheck, TradeTicket

MAX_POSITION, MAX_SECTOR, MIN_CASH, MAX_DD = 0.10, 0.30, 0.05, 0.12
MAX_POSITIONS = 8

# ASSUMPTIONS (not estimates from data): approximate % change of each sector's stocks for the scenario.
REPO_50BPS = {
    "Banking": -2.0,
    "IT": -0.5,
    "Energy": -1.0,
    "FMCG": -0.5,
    "Pharma": -0.3,
    "Telecom": -1.5,
    "Industrials": -2.0,
}
INR_M3 = {"Banking": -0.5, "IT": 2.4, "Energy": -1.5, "FMCG": -0.3, "Pharma": 1.5, "Telecom": -1.0, "Industrials": -0.8}
BANK_SPILLOVER = 0.25


@dataclass
class Candidate:
    ticker: str
    sector: str
    p: float
    confidence: float  # 0..1
    vol: float  # daily return std
    price: float


@dataclass
class RiskContext:
    sectors: dict[str, str]
    returns: pd.DataFrame  # ~1y of daily returns, columns = tickers
    betas: dict[str, float]
    limits: dict[str, float] = field(
        default_factory=lambda: {"pos": MAX_POSITION, "sector": MAX_SECTOR, "cash": MIN_CASH, "dd": MAX_DD}
    )


def conf_score(label: str) -> float:
    return {"high": 1.0, "medium": 0.7, "low": 0.4}.get(label, 0.4)


def compute_betas(returns: pd.DataFrame, market: pd.Series) -> dict[str, float]:
    out = {}
    var = float(market.var()) or 1e-9
    for c in returns.columns:
        joined = pd.concat([returns[c], market], axis=1).dropna()
        out[c] = float(joined.iloc[:, 0].cov(joined.iloc[:, 1]) / var) if len(joined) > 30 else 1.0
    return out


def _sector_weights(w: dict[str, float], sectors: dict[str, str]) -> dict[str, float]:
    out: dict[str, float] = {}
    for t, x in w.items():
        out[sectors.get(t, "Other")] = out.get(sectors.get(t, "Other"), 0.0) + x
    return out


def _cap_and_redistribute(
    w: dict[str, float], sectors: dict[str, str], pos_cap: float, sec_cap: float, iters: int = 200
) -> dict[str, float]:
    """Iteratively clip to the position and sector caps, handing excess to names with headroom.
    Excess that cannot be placed stays in cash, so the result is always feasible."""
    w = dict(w)
    for _ in range(iters):
        changed = False
        for t in w:
            if w[t] > pos_cap + 1e-12:
                w[t] = pos_cap
                changed = True
        for sec, tot in _sector_weights(w, sectors).items():
            if tot > sec_cap + 1e-12:
                f = sec_cap / tot
                for t in w:
                    if sectors.get(t) == sec:
                        w[t] *= f
                changed = True
        if not changed:
            break
    return w


def size_positions(cands: list[Candidate], ctx: RiskContext) -> tuple[dict[str, float], list[str]]:
    notes: list[str] = []
    L = ctx.limits
    if not 0 <= L["cash"] < 1:
        raise ValueError("min cash must be in [0, 1)")
    scored = [(c, max(c.p - 0.5, 0.0) * c.confidence / max(c.vol, 0.005)) for c in cands]
    scored = [(c, s) for c, s in scored if s > 0]
    scored.sort(key=lambda x: -x[1])
    scored = scored[:MAX_POSITIONS]
    if not scored:
        return {}, ["No stock currently has a forecast above 50%: the paper portfolio stays in cash."]
    total = sum(s for _, s in scored)
    invest = 1 - L["cash"]
    w = {c.ticker: invest * s / total for c, s in scored}
    w = _cap_and_redistribute(w, ctx.sectors, L["pos"], L["sector"])
    # hand back unplaced weight to names with headroom, then clip once more
    for _ in range(50):
        room = invest - sum(w.values())
        if room < 1e-6:
            break
        head = {
            t: min(L["pos"] - x, L["sector"] - _sector_weights(w, ctx.sectors).get(ctx.sectors[t], 0.0))
            for t, x in w.items()
        }
        head = {t: h for t, h in head.items() if h > 1e-9}
        if not head:
            break
        tot = sum(head.values())
        for t, h in head.items():
            w[t] += min(room * h / tot, h)
    w = {t: x for t, x in w.items() if x > 1e-6}
    w, dd_note = enforce_drawdown(w, ctx)
    if dd_note:
        notes.append(dd_note)
    return w, notes


def max_drawdown(w: dict[str, float], returns: pd.DataFrame) -> float:
    cols = [t for t in w if t in returns.columns]
    if not cols or returns.empty:
        return 0.0
    r = (returns[cols].fillna(0.0) * pd.Series({t: w[t] for t in cols})).sum(axis=1)
    eq = (1 + r).cumprod()
    peak = eq.cummax()
    return float(abs(((eq - peak) / peak).min()))


def enforce_drawdown(w: dict[str, float], ctx: RiskContext) -> tuple[dict[str, float], str]:
    lim = ctx.limits["dd"]
    dd = max_drawdown(w, ctx.returns)
    if dd <= lim:
        return w, ""
    start = dd
    for _ in range(60):
        w = {t: x * 0.95 for t, x in w.items()}
        dd = max_drawdown(w, ctx.returns)
        if dd <= lim:
            break
    return (
        w,
        f"Scaled all positions down to keep the 1-year historical drawdown at {dd * 100:.1f}% (limit {lim * 100:.0f}%, was {start * 100:.1f}%).",
    )


def _state_max(cur: float, limit: float) -> str:
    return "fail" if cur > limit + 1e-9 else "warn" if cur > 0.85 * limit else "pass"


def limit_meters(w: dict[str, float], ctx: RiskContext) -> list[RiskLimit]:
    L = ctx.limits
    cash = 1 - sum(w.values())
    top = max(w.values(), default=0.0) * 100
    sec = max(_sector_weights(w, ctx.sectors).values(), default=0.0) * 100
    dd = max_drawdown(w, ctx.returns) * 100
    cash_state = "fail" if cash < L["cash"] - 1e-9 else "warn" if cash < L["cash"] * 1.5 else "pass"
    return [
        RiskLimit(
            name="Largest position",
            current=round(top, 2),
            limit=L["pos"] * 100,
            unit="%",
            state=_state_max(top, L["pos"] * 100),
        ),  # type: ignore[arg-type]
        RiskLimit(
            name="Largest sector",
            current=round(sec, 2),
            limit=L["sector"] * 100,
            unit="%",
            state=_state_max(sec, L["sector"] * 100),
        ),  # type: ignore[arg-type]
        RiskLimit(
            name="1-year historical drawdown",
            current=round(dd, 2),
            limit=L["dd"] * 100,
            unit="%",
            state=_state_max(dd, L["dd"] * 100),
        ),  # type: ignore[arg-type]
        RiskLimit(
            name="Cash (minimum)", current=round(cash * 100, 2), limit=L["cash"] * 100, unit="%", state=cash_state
        ),  # type: ignore[arg-type]
    ]


def stress_tests(w: dict[str, float], ctx: RiskContext) -> list[StressScenario]:
    def total(fn) -> float:  # type: ignore[no-untyped-def]
        return round(sum(x * fn(t) for t, x in w.items()), 4)

    sec = ctx.sectors
    nifty = total(lambda t: ctx.betas.get(t, 1.0) * -10.0)
    repo = total(lambda t: REPO_50BPS.get(sec.get(t, ""), -1.0))
    inr = total(lambda t: INR_M3.get(sec.get(t, ""), 0.0))
    banks = total(lambda t: -15.0 if sec.get(t) == "Banking" else BANK_SPILLOVER * ctx.betas.get(t, 1.0) * -15.0 * 0.5)
    return [
        StressScenario(
            name="NIFTY -10%",
            impact_pct=nifty,
            assumption="Each holding falls by its 1-year beta to NIFTY times 10%; cash is unchanged.",
        ),
        StressScenario(
            name="Repo rate +50 bps",
            impact_pct=repo,
            assumption="ASSUMPTION: sector sensitivity table (banks -2.0%, industrials -2.0%, telecom -1.5%, energy -1.0%, others about -0.5%).",
        ),
        StressScenario(
            name="INR -3% vs USD",
            impact_pct=inr,
            assumption="ASSUMPTION: IT +2.4% and pharma +1.5% (exporters), energy -1.5% (importer), others about -0.5%.",
        ),
        StressScenario(
            name="Banks -15%",
            impact_pct=banks,
            assumption="Banking holdings fall 15%; other sectors fall 1.9% x beta (spill-over assumption).",
        ),
    ]


def check_trade(ticket: TradeTicket, w: dict[str, float], ctx: RiskContext) -> TradeCheck:
    """Would this paper trade break any limit? Pure check; nothing is executed."""
    new = dict(w)
    cur = new.get(ticket.ticker, 0.0)
    delta = ticket.weight_pct / 100
    reasons: list[str] = []
    if ticket.ticker not in ctx.sectors:
        return TradeCheck(
            allowed=False,
            limits=limit_meters(w, ctx),
            reasons=[f"{ticket.ticker} is not in the paper universe."],
            new_weight=0.0,
        )
    if ticket.action == "add":
        new[ticket.ticker] = cur + delta
    else:
        if delta > cur + 1e-9:
            reasons.append(f"Cannot reduce {ticket.weight_pct:.1f}%: the paper position is only {cur * 100:.1f}%.")
        new[ticket.ticker] = max(cur - delta, 0.0)
    limits = limit_meters({t: x for t, x in new.items() if x > 0}, ctx)
    for m in limits:
        if m.state == "fail":
            reasons.append(f"{m.name}: {m.current:.1f}{m.unit} would break the {m.limit:.0f}{m.unit} limit.")
    return TradeCheck(
        allowed=not reasons,
        limits=limits,
        reasons=reasons or ["Within every limit."],
        new_weight=round(new[ticket.ticker] * 100, 2),
    )


def weights_to_qty(w: dict[str, float], prices: dict[str, float], capital: float) -> dict[str, int]:
    return {t: int(np.floor(x * capital / prices[t])) for t, x in w.items() if prices.get(t, 0) > 0}
