"""One polite HTTP client: honest identifying User-Agent, short timeouts, no cookie priming and no
attempt to defeat bot protection. A source that refuses us is simply recorded as unavailable."""

from __future__ import annotations

import re
import threading
import time
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

import feedparser
import httpx
from bs4 import BeautifulSoup

UA = "SignalDesk-research/0.1 (PromptWaves hackathon; educational use; paper trading only)"
_client = httpx.Client(headers={"User-Agent": UA}, timeout=15.0, follow_redirects=True)
_lock = threading.Lock()
_last_call: dict[str, float] = {}


def throttled_get(url: str, min_gap_s: float = 0.0, **kw) -> httpx.Response:  # type: ignore[no-untyped-def]
    host = httpx.URL(url).host
    if min_gap_s:
        with _lock:
            wait = _last_call.get(host, 0.0) + min_gap_s - time.time()
            if wait > 0:
                time.sleep(wait)
            _last_call[host] = time.time()
    r = _client.get(url, **kw)
    r.raise_for_status()
    return r


def fetch_feed(url: str, min_gap_s: float = 0.0) -> list[dict]:
    parsed = feedparser.parse(throttled_get(url, min_gap_s).content)
    return [dict(e) for e in parsed.entries]


def html_to_text(html: str) -> str:
    soup = BeautifulSoup(html or "", "lxml")
    for t in soup(["script", "style", "noscript"]):
        t.decompose()
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n\n", soup.get_text("\n"))).strip()


def parse_dt(value: str | None) -> datetime | None:
    """Parse RSS/ISO dates to naive UTC."""
    if not value:
        return None
    try:
        dt = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            for fmt in ("%d %b, %Y %z", "%d %b, %Y +0530"):
                try:
                    dt = datetime.strptime(value, fmt)
                    break
                except ValueError:
                    continue
            else:
                return None
    if dt.tzinfo:
        dt = dt.astimezone(UTC).replace(tzinfo=None)
    return dt
