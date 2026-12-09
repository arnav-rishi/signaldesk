"""Pipeline stages 1-2: ingest live documents, then run the integrity gate and persist its decisions."""

from __future__ import annotations

import logging
import time

from sqlalchemy.orm import Session

from app.config import TICKERS
from app.ingest import filings, news
from app.ingest.normalise import normalise
from app.ingest.uploads import Parsed
from app.integrity.gate import GateResult, evaluate_documents
from app.schemas import FeedItemIn, SourceDocument
from app.store import repo

log = logging.getLogger(__name__)
_last: dict[str, float] = {}
TTL_S = 900


def _stale(key: str, ttl: float = TTL_S) -> bool:
    return time.time() - _last.get(key, 0) > ttl


def refresh_macro(s: Session, force: bool = False) -> int:
    if not (force or _stale("macro")):
        return 0
    new = 0
    sebi = filings.fetch_sebi()
    for d in filings.fetch_rbi() + sebi[:6]:
        new += repo.save_document(s, d)[1]
    _last["macro"] = time.time()
    return new


def refresh_ticker(s: Session, ticker: str, force: bool = False, enrich: int = 3) -> int:
    if not (force or _stale(ticker)):
        return 0
    docs = news.fetch_news(ticker, enrich=enrich) + filings.fetch_nse(ticker)
    docs += filings.sebi_for(ticker, filings.fetch_sebi())
    new = sum(repo.save_document(s, d)[1] for d in docs)
    _last[ticker] = time.time()
    return new


def detect_ticker(text: str) -> str | None:
    hits = [t for t in TICKERS if news.mentions(t, text)]
    return hits[0] if len(hits) == 1 else None


def doc_from_feed_item(item: FeedItemIn, parsed: Parsed | None = None) -> dict:
    """Judge-added item -> document. Tier comes from the URL's domain, never from item.type."""
    text = parsed.text if parsed else item.text
    ticker = item.ticker if item.ticker in TICKERS else detect_ticker(text)
    title = (text.strip().splitlines() or ["Judge item"])[0][:120]
    raw = normalise(
        title=title,
        text=text,
        url=item.source_url,
        publisher=item.source_name or None,
        published_at=item.published_at,
        kind=item.type if ticker else "macro",
        ticker=ticker,
        page_breaks=parsed.page_breaks if parsed else None,
    )
    raw["hidden_spans"] = [h.model_dump() for h in parsed.hidden] if parsed else []
    raw["origin"] = "user"
    if item.type == "document" or parsed:
        raw["kind"] = "document"
    return raw


def gate_window(
    s: Session, ticker: str, run_id: str, use_classifier: bool = True
) -> tuple[list[SourceDocument], dict[str, GateResult]]:
    docs = repo.recent_documents(s, ticker, days=14)
    results = evaluate_documents(docs, use_classifier=use_classifier)
    for d in docs:
        r = results[d.doc_id]
        reasons = list(dict.fromkeys(r.codes + ([r.pending_reason] if r.pending_reason else [])))
        repo.set_gate(s, d.doc_id, r.decision, r.sanitised_text, r.tier, r.eligible, reasons)
        repo.clear_flags_for_doc(s, d.doc_id)
        repo.save_flags(s, run_id, r.flags)
        d.gate_decision, d.eligible, d.tier, d.gate_reasons = r.decision, r.eligible, r.tier, reasons  # type: ignore[assignment]
    return docs, results
