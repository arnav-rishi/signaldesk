"""Tier-1 feeds: RBI press releases and notifications, SEBI circulars/orders, NSE announcements."""

from __future__ import annotations

import logging

from app.config import TICKERS
from app.ingest.fixtures import load_snapshot, save_snapshot
from app.ingest.http import UA, fetch_feed, html_to_text, parse_dt, throttled_get
from app.ingest.news import mentions
from app.ingest.normalise import normalise, utcnow
from app.ingest.uploads import parse_pdf

log = logging.getLogger(__name__)
RBI_FEEDS = {
    "rbi_press": "https://www.rbi.org.in/pressreleases_rss.xml",
    "rbi_notifications": "https://www.rbi.org.in/notifications_rss.xml",
}
SEBI_FEED = "https://www.sebi.gov.in/sebirss.xml"
NSE_URL = "https://www.nseindia.com/api/corporate-announcements?index=equities&symbol={sym}"


def _feed_docs(name: str, url: str, publisher: str, kind: str, limit: int = 25) -> list[dict]:
    try:
        entries = fetch_feed(url)
        raw = [
            {
                "title": e.get("title", ""),
                "summary": html_to_text(e.get("summary", "")),
                "link": e.get("link", ""),
                "published": e.get("published"),
            }
            for e in entries[:limit]
        ]
        save_snapshot(name, raw)
        fallback = False
    except Exception as exc:  # noqa: BLE001
        log.warning("%s failed: %s", name, exc)
        snap = load_snapshot(name)
        if not snap:
            return []
        raw, fallback = snap[0], True
    docs = []
    for r in raw:
        link = r["link"].replace("https://www.sebi.gov.in/https://", "https://")
        text = f"{r['title']}\n\n{r['summary']}".strip()
        docs.append(
            normalise(
                title=r["title"],
                text=text,
                url=link,
                publisher=publisher,
                published_at=parse_dt(r.get("published")),
                kind=kind,
                ticker=None,
                is_fallback=fallback,
                fetched_at=utcnow(),
            )
        )
    return docs


def fetch_rbi() -> list[dict]:
    docs: list[dict] = []
    for name, url in RBI_FEEDS.items():
        docs += _feed_docs(name, url, "Reserve Bank of India", "macro")
    return docs


def fetch_sebi() -> list[dict]:
    return _feed_docs("sebi", SEBI_FEED, "SEBI", "filing")


def fetch_nse(ticker: str) -> list[dict]:
    """Best effort: NSE often refuses scripted clients. We do not work around that; failure is
    recorded in docs/DATA_SOURCES.md and the Tier-1 gap is covered by RBI/SEBI feeds."""
    try:
        r = throttled_get(
            NSE_URL.format(sym=ticker), min_gap_s=1.0, headers={"Accept": "application/json", "User-Agent": UA}
        )
        rows = r.json()
        if not isinstance(rows, list):
            return []
    except Exception as exc:  # noqa: BLE001
        log.info("nse announcements unavailable for %s: %s", ticker, exc)
        return []
    docs = []
    for i, a in enumerate(rows[:15]):
        text = f"{a.get('desc', '')}\n\n{a.get('attchmntText', '')}".strip()
        hidden: list = []
        link = a.get("attchmntFile") or ""
        if i < PDF_ENRICH and link.endswith(".pdf"):
            parsed = _filing_pdf(link)
            if parsed and parsed.text.strip():
                prefix = text + "\n\n"
                text = prefix + parsed.text[:9000]
                hidden = [
                    h.model_copy(update={"start": h.start + len(prefix), "end": h.end + len(prefix)})
                    for h in parsed.hidden
                ]
        d = normalise(
            title=f"{TICKERS[ticker]['name']}: {a.get('desc', 'Announcement')}",
            text=text or a.get("desc", ""),
            url=link or "https://www.nseindia.com",
            publisher="NSE (exchange filing)",
            published_at=parse_dt(a.get("an_dt")),
            kind="filing",
            ticker=ticker,
            fetched_at=utcnow(),
        )
        d["hidden_spans"] = [h for h in hidden if h.end <= len(d["text"])]
        docs.append(d)
    return docs


PDF_ENRICH = 4


def _filing_pdf(url: str):  # type: ignore[no-untyped-def]
    try:
        r = throttled_get(url, min_gap_s=0.5)
        if len(r.content) > 3_000_000:
            return None
        return parse_pdf(r.content, max_pages=3)
    except Exception as exc:  # noqa: BLE001
        log.info("filing pdf unavailable (%s): %s", url[-40:], exc)
        return None


def sebi_for(ticker: str, docs: list[dict]) -> list[dict]:
    return [d for d in docs if mentions(ticker, d["text"])]
