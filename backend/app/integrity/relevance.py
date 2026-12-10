"""Relevance check for judge/user-supplied items. A datasheet for welding rods is not market evidence: it must not be
ingested, debated or allowed anywhere near a forecast. Live feeds are already topical, so only user items are checked."""

from __future__ import annotations

import re

from app.config import TICKERS
from app.ingest.news import ALIASES
from app.integrity.textutil import fold

STRONG = re.compile(r"\b(rbi|reserve bank|repo|sebi|nifty|sensex|nse|bse|rupee|inr|monetary policy|mpc|fii|fpi|ipo)\b")
FINANCE = re.compile(
    r"\b(stock|stocks|share|shares|equity|market|markets|bank|banks|banking|earnings|profit|revenue|quarter|quarterly|dividend|"
    r"inflation|interest rate|rate hike|rate cut|gdp|budget|crude|brokerage|analyst|target price|results|net interest margin|"
    r"loan|loans|deposit|deposits|investor|investors|listed|exchange|filing|disclosure|regulation|regulator|fund|mutual fund)\b"
)


def is_relevant(text: str) -> bool:
    """True if the text mentions a covered company/ticker, a strong market term, or at least three finance terms."""
    low = fold(text)[0]
    if any(t.lower() in low for t in TICKERS) or any(a in f" {low} " for al in ALIASES.values() for a in al):
        return True
    if any(v["name"].lower() in low for v in TICKERS.values()):
        return True
    if STRONG.search(low):
        return True
    return len({m.group(0) for m in FINANCE.finditer(low)}) >= 3
