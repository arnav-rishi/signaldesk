"""Live news: yfinance news, Google News RSS (throttled), Economic Times markets RSS."""

from __future__ import annotations

import logging
import re
from datetime import datetime
from urllib.parse import quote_plus

import yfinance as yf

from app.config import TICKERS
from app.ingest.fixtures import load_snapshot, save_snapshot
from app.ingest.http import fetch_feed, html_to_text, parse_dt, throttled_get
from app.ingest.normalise import normalise, utcnow

log = logging.getLogger(__name__)
ET_FEEDS = [
    "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
    "https://economictimes.indiatimes.com/markets/stocks/rssfeeds/2146842.cms",
]
ALIASES = {
    "RELIANCE": ["reliance industries", "reliance", "ril", "jio"],
    "HDFCBANK": ["hdfc bank", "hdfcbank"],
    "INFY": ["infosys", "infy"],
    "TCS": ["tcs", "tata consultancy"],
    "ICICIBANK": ["icici bank", "icicibank"],
    "BHARTIARTL": ["bharti airtel", "airtel"],
    "ITC": [" itc ", "itc ltd", "itc's"],
    "SUNPHARMA": ["sun pharma", "sunpharma"],
    "LT": ["larsen", "l&t", "l & t"],
    "SBIN": ["state bank of india", "sbi ", "sbin"],
}


def mentions(ticker: str, text: str) -> bool:
    low = f" {text.lower()} "
    return any(a in low for a in ALIASES[ticker])


def _yf_news(ticker: str) -> list[dict]:
    out = []
    for n in yf.Ticker(TICKERS[ticker]["yf"]).news or []:
        c = n.get("content") or n
        url = (
            (c.get("canonicalUrl") or {}).get("url") or (c.get("clickThroughUrl") or {}).get("url") or c.get("link", "")
        )
        title = c.get("title", "")
        if not title:
            continue
        summary = html_to_text(c.get("summary") or c.get("description") or "")
        out.append(
            {
                "title": title,
                "text": f"{title}\n\n{summary}".strip(),
                "url": url,
                "publisher": (c.get("provider") or {}).get("displayName") or c.get("publisher", "Yahoo Finance"),
                "tier_url": url,
                "published": c.get("pubDate") or c.get("displayTime"),
            }
        )
    return out


def _google_news(ticker: str) -> list[dict]:
    q = quote_plus(f'"{TICKERS[ticker]["name"]}" OR {ticker} stock when:7d')
    url = f"https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en"
    out = []
    for e in fetch_feed(url, min_gap_s=2.5)[:12]:
        src = e.get("source") or {}
        title = re.sub(r"\s+-\s+[^-]+$", "", e.get("title", "")).strip()
        out.append(
            {
                "title": title,
                "text": f"{title}\n\nReported by {src.get('title', 'Google News')}.",
                "url": e.get("link", ""),
                "publisher": src.get("title", "Google News"),
                "tier_url": src.get("href", ""),
                "published": e.get("published"),
            }
        )
    return out


def _et_news(ticker: str) -> list[dict]:
    out = []
    for feed in ET_FEEDS:
        for e in fetch_feed(feed):
            title, summ = e.get("title", ""), html_to_text(e.get("summary", ""))
            if mentions(ticker, f"{title} {summ}"):
                out.append(
                    {
                        "title": title,
                        "text": f"{title}\n\n{summ}".strip(),
                        "url": e.get("link", ""),
                        "publisher": "Economic Times",
                        "tier_url": e.get("link", ""),
                        "published": e.get("published"),
                    }
                )
    return out


def article_body(url: str, limit: int = 4000) -> str:
    """Best-effort full text for direct publisher links (not Google redirects)."""
    try:
        html = throttled_get(url, min_gap_s=0.5).text
    except Exception:  # noqa: BLE001
        return ""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "lxml")
    paras = [p.get_text(" ", strip=True) for p in soup.find_all("p")]
    return "\n\n".join(p for p in paras if len(p) > 60)[:limit]


def raw_news(ticker: str) -> tuple[list[dict], bool]:
    """Collect from every live source; return (items, used_fallback)."""
    items: list[dict] = []
    for name, fn in (("yfinance", _yf_news), ("googlenews", _google_news), ("et", _et_news)):
        try:
            got = fn(ticker)
            log.info("news[%s] %s -> %d", name, ticker, len(got))
            items += got
        except Exception as exc:  # noqa: BLE001
            log.warning("news source %s failed for %s: %s", name, ticker, exc)
    if items:
        save_snapshot(f"news_{ticker}", items)
        return items, False
    snap = load_snapshot(f"news_{ticker}")
    return (snap[0], True) if snap else ([], False)


def fetch_news(ticker: str, enrich: int = 3) -> list[dict]:
    raw, fallback = raw_news(ticker)
    docs, seen = [], set()
    for i, r in enumerate(raw):
        key = r["title"].lower()[:90]
        if key in seen:
            continue
        seen.add(key)
        text = r["text"]
        if i < enrich and "news.google.com" not in r["url"] and r["tier_url"]:
            body = article_body(r["url"])
            if body:
                text = f"{r['title']}\n\n{body}"
        pub: datetime | None = parse_dt(r.get("published"))
        docs.append(
            normalise(
                title=r["title"],
                text=text,
                url=r["url"],
                publisher=r["publisher"],
                published_at=pub,
                kind="news",
                ticker=ticker,
                is_fallback=fallback,
                tier_url=r["tier_url"],
                fetched_at=utcnow(),
            )
        )
    return docs
