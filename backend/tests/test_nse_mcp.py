from __future__ import annotations

import json

import httpx

from app.ingest import nse_mcp
from app.ingest.nse_mcp import live_quotes as real_live_quotes  # captured before the autouse offline patch


class StubClient:
    """Stands in for httpx.Client: answers MCP tools/call JSON-RPC with canned NSE payloads."""

    def __init__(self, payload: dict) -> None:
        self.payload = payload

    def post(self, url, headers=None, json=None):  # type: ignore[no-untyped-def]
        text = __import__("json").dumps(self.payload)
        body = {"jsonrpc": "2.0", "id": 3, "result": {"content": [{"type": "text", "text": text}], "isError": False}}
        return httpx.Response(200, json=body, request=httpx.Request("POST", url))


def test_stock_quote_is_parsed_and_only_the_exact_eq_symbol_is_used() -> None:
    payload = {
        "stocks": [
            {
                "symbol": "ITCHOTELS",
                "series": "EQ",
                "lastTradedPrice": 200.0,
                "perChange": 1.0,
                "latestTimestamp": "t",
                "preClosePrice": 198.0,
            },
            {
                "symbol": "ITC",
                "series": "BE",
                "lastTradedPrice": 1.0,
                "perChange": 0.0,
                "latestTimestamp": "t",
                "preClosePrice": 1.0,
            },
            {
                "symbol": "ITC",
                "series": "EQ",
                "lastTradedPrice": 301.1,
                "perChange": 0.2,
                "latestTimestamp": "2026-12-10 15:40:22",
                "preClosePrice": 300.5,
            },
        ]
    }
    sym, live = nse_mcp._stock(StubClient(payload), "ITC")  # type: ignore[arg-type]
    assert (
        sym == "ITC"
        and live is not None
        and live.price == 301.1
        and live.prev_close == 300.5
        and live.as_of.startswith("2026-12-10")
    )


def test_missing_symbol_returns_none() -> None:
    assert nse_mcp._stock(StubClient({"stocks": []}), "ZZZ")[1] is None  # type: ignore[arg-type]


def test_index_change_is_derived_from_previous_close_not_a_field_name() -> None:
    live = nse_mcp._index(StubClient({"index": {"last": 25719.45, "previousClose": 25963.35}}))  # type: ignore[arg-type]
    assert live is not None and live.change_pct == -0.94


def test_unreachable_nse_returns_no_quotes_instead_of_raising(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    def boom(*a, **k):  # type: ignore[no-untyped-def]
        raise httpx.ConnectError("blocked")

    monkeypatch.setattr(nse_mcp.httpx, "Client", boom)
    monkeypatch.setattr(nse_mcp, "_cache", None)
    monkeypatch.setattr(nse_mcp, "_failed_until", 0.0)
    assert real_live_quotes(force=True) == {}
    assert json.dumps({}) == "{}"
