"""Live prices via yfinance (no API key). NSE tickers end in .NS; benchmark is ^NSEI (NIFTY 50)."""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass

import pandas as pd
import yfinance as yf

from app.config import INDEX_YF, TICKERS
from app.ingest.fixtures import load_snapshot, save_snapshot
from app.ingest.normalise import utcnow

log = logging.getLogger(__name__)
_CACHE: dict[str, tuple[float, PriceData]] = {}
TTL_S = 600


@dataclass
class PriceData:
    close: pd.DataFrame  # columns: tickers + "NIFTY"
    volume: pd.DataFrame
    is_fallback: bool
    as_of: pd.Timestamp


def _download(period: str) -> PriceData:
    symbols = [v["yf"] for v in TICKERS.values()] + [INDEX_YF]
    raw = yf.download(symbols, period=period, auto_adjust=True, progress=False, group_by="column", threads=True)
    if raw is None or raw.empty:
        raise RuntimeError("yfinance returned no data")
    rename = {v["yf"]: k for k, v in TICKERS.items()} | {INDEX_YF: "NIFTY"}
    close = raw["Close"].rename(columns=rename).dropna(how="all").ffill()
    volume = raw["Volume"].rename(columns=rename).reindex(close.index).fillna(0)
    close.index = pd.to_datetime(close.index).tz_localize(None)
    volume.index = close.index
    if "NIFTY" not in close.columns or close.shape[0] < 60:
        raise RuntimeError("incomplete price history")
    return PriceData(close, volume, False, close.index[-1])


def _to_snapshot(pd_: PriceData) -> dict:
    return {
        "dates": [d.strftime("%Y-%m-%d") for d in pd_.close.index],
        "close": {c: [None if pd.isna(x) else round(float(x), 4) for x in pd_.close[c]] for c in pd_.close.columns},
        "volume": {c: [int(x) for x in pd_.volume[c]] for c in pd_.volume.columns},
    }


def _from_snapshot(payload: dict) -> PriceData:
    idx = pd.to_datetime(payload["dates"])
    close = pd.DataFrame(payload["close"], index=idx).astype(float)
    volume = pd.DataFrame(payload["volume"], index=idx).astype(float)
    return PriceData(close, volume, True, idx[-1])


_warming: set[str] = set()


def _warm_in_background(period: str) -> None:
    def run() -> None:
        try:
            get_prices(period, force=True)
        except Exception:  # noqa: BLE001
            log.warning("background price refresh failed")
        finally:
            _warming.discard(period)

    if period not in _warming:
        _warming.add(period)
        threading.Thread(target=run, daemon=True).start()


def get_prices(period: str = "5y", force: bool = False, fast: bool = False) -> PriceData:
    """`fast=True` (used by request handlers): never block a page on a live download. With a cold cache it serves the
    labelled snapshot at once (is_fallback=True) and refreshes live data in the background."""
    hit = _CACHE.get(period)
    if hit and not force and time.time() - hit[0] < TTL_S:
        return hit[1]
    if fast and hit is None:
        snap = load_snapshot(f"prices_{period}")
        if snap is not None:
            _warm_in_background(period)
            return _from_snapshot(snap[0])
    if fast and hit is not None and not force:
        _warm_in_background(period)  # stale: serve what we have, refresh quietly
        return hit[1]
    try:
        data = _download(period)
        save_snapshot(f"prices_{period}", _to_snapshot(data))
    except Exception as exc:  # noqa: BLE001 - any live failure degrades to a labelled snapshot
        log.warning("live prices failed (%s); trying snapshot", exc)
        snap = load_snapshot(f"prices_{period}")
        if snap is None:
            raise
        data = _from_snapshot(snap[0])
    _CACHE[period] = (time.time(), data)
    return data


def latest_quotes() -> tuple[dict[str, tuple[float, float]], bool, pd.Timestamp]:
    """{ticker: (last_price, change_pct)}, is_fallback, as_of."""
    d = get_prices("5y", fast=True)
    last, prev = d.close.iloc[-1], d.close.iloc[-2]
    out = {c: (float(last[c]), float((last[c] / prev[c] - 1) * 100)) for c in d.close.columns if c != "NIFTY"}
    return out, d.is_fallback, d.as_of


def data_as_of() -> str:
    return utcnow().isoformat()
