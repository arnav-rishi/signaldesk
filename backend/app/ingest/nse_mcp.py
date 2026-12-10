"""NSE India's official MCP server (https://www.nseindia.in/nse-mcp): live cash-market quotes refreshed every minute.

Free, no key, read-only. NSE's terms allow informational, NON-commercial use ("educational and research purposes only"),
which is what this project is. We identify ourselves honestly, cache for 60 s and make at most one request per stock per
minute. If NSE is unreachable the app falls back to yfinance and says so (the price_source label changes)."""

from __future__ import annotations

import json
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import httpx

from app.config import TICKERS
from app.ingest.http import UA

log = logging.getLogger(__name__)
URL = "https://mcp.nseindia.in/cmmkt/mcp"
HEADERS = {"User-Agent": UA, "Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
SOURCE = "NSE India (live, refreshed every minute)"
TTL_S = 60
_lock = threading.Lock()
_cache: tuple[float, dict[str, Live]] | None = None
_failed_until = 0.0


@dataclass(frozen=True)
class Live:
    price: float
    change_pct: float
    as_of: str  # NSE's own timestamp, IST
    prev_close: float


def _rpc(client: httpx.Client, method: str, params: dict | None = None, rid: int = 1) -> dict:
    body: dict = {"jsonrpc": "2.0", "id": rid, "method": method}
    if params is not None:
        body["params"] = params
    r = client.post(URL, headers=HEADERS, json=body)
    r.raise_for_status()
    return r.json()


def _tool(client: httpx.Client, name: str, args: dict) -> dict:
    out = _rpc(client, "tools/call", {"name": name, "arguments": args}, rid=3)
    res = out.get("result", {})
    if res.get("isError") or not res.get("content"):
        raise RuntimeError(f"tool {name} failed")
    return json.loads(res["content"][0]["text"])


def _stock(client: httpx.Client, symbol: str) -> tuple[str, Live | None]:
    data = _tool(client, "cm_get_equity_stocks", {"limit": 20, "symbolFilter": symbol})
    for s in data.get("stocks", []):
        if s.get("symbol") == symbol and s.get("series") == "EQ":
            return symbol, Live(
                float(s["lastTradedPrice"]),
                float(s["perChange"]),
                str(s.get("latestTimestamp", "")),
                float(s["preClosePrice"]),
            )
    return symbol, None


def _index(client: httpx.Client) -> Live | None:
    d = _tool(client, "cm_get_index_quote", {"indexName": "NIFTY 50"})
    q = d
    for _ in range(3):  # the quote may be nested one or two levels down
        if any(k in q for k in ("last", "lastPrice", "indexValue")):
            break
        nxt = next((v for v in q.values() if isinstance(v, dict)), None)
        if nxt is None:
            return None
        q = nxt
    last = q.get("last") or q.get("lastPrice") or q.get("indexValue")
    prev = q.get("previousClose") or q.get("prevClose") or q.get("preClose")
    if last is None or not prev:
        return None
    # derive the change ourselves rather than trusting a field name
    return Live(
        float(last),
        round((float(last) / float(prev) - 1) * 100, 2),
        str(q.get("timestamp") or q.get("latestTimestamp") or ""),
        float(prev),
    )


def live_quotes(force: bool = False) -> dict[str, Live]:
    """{ticker or 'NIFTY': Live}. Empty dict when NSE is unreachable (callers fall back to yfinance)."""
    global _cache, _failed_until
    with _lock:
        now = time.time()
        if _cache and not force and now - _cache[0] < TTL_S:
            return _cache[1]
        if now < _failed_until:
            return _cache[1] if _cache else {}
    try:
        with httpx.Client(timeout=12) as c:
            _rpc(
                c,
                "initialize",
                {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": {"name": "signaldesk", "version": "0.1"},
                },
            )
            with ThreadPoolExecutor(5) as pool:
                got = dict(pool.map(lambda t: _stock(c, t), TICKERS))
            out = {t: v for t, v in got.items() if v}
            try:
                idx = _index(c)
                if idx:
                    out["NIFTY"] = idx
            except Exception:  # noqa: BLE001
                log.info("NSE index quote unavailable")
        if not out:
            raise RuntimeError("no quotes returned")
        with _lock:
            _cache = (time.time(), out)
        return out
    except Exception as exc:  # noqa: BLE001 - never break a page because a free feed is down
        log.warning("NSE MCP unavailable (%s); falling back to yfinance", exc)
        with _lock:
            _failed_until = time.time() + 30
            return _cache[1] if _cache else {}
