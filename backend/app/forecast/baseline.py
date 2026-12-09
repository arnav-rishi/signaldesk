"""Quant prior: P(stock beats NIFTY 50 over the next 20 trading days).

Regularised logistic regression pooled over the 10 stocks, validated walk-forward (expanding window,
refit monthly, 20-day embargo so no label leaks). Out-of-sample predictions give the Brier score, hit
rate and reliability bins. IMPORTANT: this backtest covers the QUANTITATIVE PRIOR ONLY - the evidence
and debate layers on top of it have no historical backtest.
"""

from __future__ import annotations

import json
import logging
import math
import threading
import time
from datetime import UTC, datetime

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from app.config import BACKEND_DIR, TICKERS
from app.ingest.prices import PriceData, get_prices
from app.schemas import Calibration, CalibrationPoint, PastForecast

log = logging.getLogger(__name__)
HORIZON = 20
FEATURES = ["rel_mom_1m", "rel_mom_3m", "vol_20d", "dist_52w_high", "volume_trend"]
OUT = BACKEND_DIR / "data" / "baseline.json"
NOTE = (
    "This backtest covers the quantitative prior only (momentum, volatility, distance from 52-week high, volume trend). "
    "The evidence ledger and agent debate that adjust it are not backtested."
)


def build_dataset(d: PriceData) -> pd.DataFrame:
    close, vol = d.close, d.volume
    nifty = close["NIFTY"]
    rows = []
    for t in TICKERS:
        if t not in close:
            continue
        p, v = close[t], vol[t].replace(0, np.nan)
        df = pd.DataFrame(
            {
                "rel_mom_1m": p.pct_change(21) - nifty.pct_change(21),
                "rel_mom_3m": p.pct_change(63) - nifty.pct_change(63),
                "vol_20d": p.pct_change().rolling(20).std() * math.sqrt(252),
                "dist_52w_high": p / p.rolling(252, min_periods=120).max() - 1,
                "volume_trend": np.log(v.rolling(20).mean() / v.rolling(60).mean()),
            }
        )
        fwd = p.shift(-HORIZON) / p - 1
        nfwd = nifty.shift(-HORIZON) / nifty - 1
        df["y"] = np.where(fwd.notna() & nfwd.notna(), (fwd > nfwd).astype(float), np.nan)
        df["ticker"] = t
        df["date"] = df.index
        rows.append(df)
    return pd.concat(rows).replace([np.inf, -np.inf], np.nan)


def _fit(train: pd.DataFrame) -> tuple[StandardScaler, LogisticRegression]:
    sc = StandardScaler().fit(train[FEATURES])
    lr = LogisticRegression(C=0.02, max_iter=500).fit(sc.transform(train[FEATURES]), train["y"])
    return sc, lr


def walk_forward(data: pd.DataFrame, min_train_days: int = 504, step: int = 21) -> pd.DataFrame:
    lab = data.dropna(subset=FEATURES + ["y"]).sort_values("date")
    dates = sorted(lab["date"].unique())
    preds = []
    for i in range(min_train_days, len(dates), step):
        block = dates[i : i + step]
        cutoff = dates[i - HORIZON - 1]  # embargo: training labels must be fully realised before the block starts
        train = lab[lab["date"] <= cutoff]
        if train["y"].nunique() < 2 or len(train) < 500:
            continue
        sc, lr = _fit(train)
        test = lab[lab["date"].isin(block)].copy()
        test["p"] = lr.predict_proba(sc.transform(test[FEATURES]))[:, 1]
        preds.append(test[["date", "ticker", "p", "y"]])
    if not preds:
        raise RuntimeError("not enough history for walk-forward validation")
    return pd.concat(preds)


def calibration_from(oos: pd.DataFrame) -> Calibration:
    p, y = oos["p"].to_numpy(), oos["y"].to_numpy()
    brier = float(np.mean((p - y) ** 2))
    bins = []
    edges = np.linspace(0, 1, 11)
    for lo, hi in zip(edges[:-1], edges[1:], strict=False):
        m = (p >= lo) & ((p < hi) | (hi == 1.0))
        if m.sum() >= 5:
            bins.append(
                CalibrationPoint(
                    bin_low=round(lo, 2),
                    bin_high=round(hi, 2),
                    mean_predicted=round(float(p[m].mean()), 4),
                    observed_freq=round(float(y[m].mean()), 4),
                    count=int(m.sum()),
                )
            )
    ds = sorted(oos["date"].unique())
    past: list[PastForecast] = []
    tick = list(TICKERS)
    for k, dt in enumerate(ds[::-HORIZON][:20]):
        t = tick[k % len(tick)]
        row = oos[(oos["date"] == dt) & (oos["ticker"] == t)]
        if row.empty:
            row = oos[oos["date"] == dt].head(1)
        r = row.iloc[0]
        past.append(
            PastForecast(
                ticker=r["ticker"],
                date=pd.Timestamp(dt).strftime("%Y-%m-%d"),
                predicted_p=round(float(r["p"]), 4),
                outcome=int(r["y"]),
            )
        )
    return Calibration(
        brier=round(brier, 4),
        naive_brier=0.25,
        hit_rate=round(float(np.mean((p > 0.5) == (y > 0.5))), 4),
        n_predictions=int(len(p)),
        bins=bins,
        past=past,
        note=NOTE,
        generated_at=datetime.now(UTC),
    )


def logit_sd_from(cal: Calibration) -> float:
    """Heuristic interval width: wider when the reliability curve deviates from the diagonal."""
    if not cal.bins:
        return 0.45
    n = sum(b.count for b in cal.bins)
    rmse = math.sqrt(sum(b.count * (b.observed_freq - b.mean_predicted) ** 2 for b in cal.bins) / n)
    return round(min(max(0.3 + 3 * rmse, 0.3), 0.8), 3)


def compute_baseline(d: PriceData | None = None) -> dict:
    d = d or get_prices("5y")
    data = build_dataset(d)
    oos = walk_forward(data)
    cal = calibration_from(oos)
    lab = data.dropna(subset=FEATURES + ["y"])
    sc, lr = _fit(lab)
    latest = data.dropna(subset=FEATURES).sort_values("date").groupby("ticker").tail(1)
    probs = lr.predict_proba(sc.transform(latest[FEATURES]))[:, 1]
    priors = {r.ticker: round(float(p), 4) for r, p in zip(latest.itertuples(), probs, strict=False)}
    feats = {r.ticker: {f: round(float(getattr(r, f)), 4) for f in FEATURES} for r in latest.itertuples()}
    vols = {t: float(d.close[t].pct_change().tail(60).std()) for t in TICKERS if t in d.close}
    return {
        "priors": priors,
        "features": feats,
        "daily_vol": vols,
        "logit_sd": logit_sd_from(cal),
        "calibration": cal.model_dump(mode="json"),
        "as_of": str(d.as_of.date()),
        "is_fallback": d.is_fallback,
        "computed_at": time.time(),
    }


_mem: dict | None = None
_lock = threading.Lock()


def get_baseline(max_age_s: float = 12 * 3600, force: bool = False) -> dict:
    with _lock:
        return _get_baseline(max_age_s, force)


def _get_baseline(max_age_s: float, force: bool) -> dict:
    global _mem
    if _mem and not force and time.time() - _mem["computed_at"] < max_age_s:
        return _mem
    if not force and OUT.exists():
        try:
            saved = json.loads(OUT.read_text(encoding="utf-8"))
            if time.time() - saved["computed_at"] < max_age_s:
                _mem = saved
                return saved
        except (json.JSONDecodeError, KeyError):
            pass
    _mem = compute_baseline()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(_mem), encoding="utf-8")
    log.info("baseline computed: brier=%s", _mem["calibration"]["brier"])
    return _mem


def get_calibration() -> Calibration:
    return Calibration.model_validate(get_baseline()["calibration"])
