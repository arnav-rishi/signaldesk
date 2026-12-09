"""Normalise any raw item into a SourceDocument-shaped dict: hash, publisher, tier, chunks.

Chunks carry character offsets into `text`, so slicing text[start:end] returns the exact chunk.
"""

from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime

from app.ingest.tiers import host_of, publisher_from_host, tier_from_domain
from app.schemas import Chunk

CHUNK_TARGET = 900


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def content_hash(text: str) -> str:
    norm = re.sub(r"\s+", " ", text).strip().lower()
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def chunk_text(text: str, target: int = CHUNK_TARGET, page_breaks: list[int] | None = None) -> list[Chunk]:
    """Split on paragraph/sentence boundaries into contiguous spans covering the entire text."""
    chunks: list[Chunk] = []
    n = len(text)
    pos = 0
    while pos < n:
        end = min(pos + target, n)
        if end < n:
            window = text[pos:end]
            cut = max(window.rfind("\n\n"), window.rfind(". "), window.rfind("\n"))
            if cut > target * 0.4:
                end = pos + cut + (2 if window[cut : cut + 2] == ". " else 1)
        page = None
        if page_breaks:
            page = 1 + sum(1 for b in page_breaks if b <= pos)
        chunks.append(Chunk(chunk_id=f"c{len(chunks)}", start=pos, end=end, page=page))
        pos = end
    return chunks


def normalise(
    *,
    title: str,
    text: str,
    url: str = "",
    publisher: str | None = None,
    published_at: datetime | None = None,
    kind: str = "news",
    ticker: str | None = None,
    is_fallback: bool = False,
    fetched_at: datetime | None = None,
    page_breaks: list[int] | None = None,
    tier_url: str | None = None,
) -> dict:
    """`tier_url` lets aggregators (Google News) supply the true publisher domain for tiering."""
    host = host_of(tier_url or url)
    return {
        "title": title.strip()[:300] or "(untitled)",
        "publisher": (publisher or publisher_from_host(host)).strip(),
        "url": url,
        "published_at": published_at,
        "fetched_at": fetched_at or utcnow(),
        "tier": tier_from_domain(host),
        "content_hash": content_hash(text),
        "text": text,
        "chunks": chunk_text(text, page_breaks=page_breaks),
        "is_fallback": is_fallback,
        "ticker": ticker,
        "kind": kind,
    }
