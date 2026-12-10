from __future__ import annotations

import itertools
from datetime import datetime, timedelta

import pytest

from app.ingest.normalise import normalise
from app.llm import set_llm
from app.schemas import HiddenSpan, SourceDocument

_ids = itertools.count(1)


def mkdoc(
    text: str,
    url: str = "",
    title: str = "Item",
    publisher: str | None = None,
    ticker: str | None = "HDFCBANK",
    kind: str = "news",
    hidden: list[tuple[int, int, str]] | None = None,
    minutes_ago: int = 0,
) -> SourceDocument:
    raw = normalise(
        title=title,
        text=text,
        url=url,
        publisher=publisher,
        kind=kind,
        ticker=ticker,
        published_at=datetime(2026, 12, 9, 10, 0) - timedelta(minutes=minutes_ago),
    )
    raw["doc_id"] = f"D{next(_ids)}"
    raw["hidden_spans"] = [HiddenSpan(start=s, end=e, reason=r) for s, e, r in (hidden or [])]
    return SourceDocument.model_validate(raw)


@pytest.fixture(autouse=True)
def _no_llm(monkeypatch):
    """Unit tests never touch a real provider, even when backend/.env holds a real key."""
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.setenv("LLM_MAX_RPM", "0")
    monkeypatch.setenv("GNANI_API_KEY", "")  # tests never spend voice credits
    set_llm(None)
    from app.config import get_settings

    get_settings.cache_clear()
    yield
    set_llm(None)


@pytest.fixture(autouse=True)
def _offline_quotes(monkeypatch):
    """Tests never call NSE's MCP; individual tests patch live_quotes when they need quotes."""
    from app.ingest import nse_mcp

    monkeypatch.setattr(nse_mcp, "live_quotes", lambda force=False: {})
