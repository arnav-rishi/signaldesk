"""Persistence helpers. All DB access for the pipeline goes through here."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.ingest.normalise import utcnow
from app.schemas import (
    Chunk,
    Claim,
    Debate,
    FeedItem,
    FeedItemIn,
    Forecast,
    IntegrityFlag,
    SourceDocument,
)
from app.store import models as m


def new_id(prefix: str) -> str:
    return f"{prefix}{uuid.uuid4().hex[:8]}"


# ---------------------------------------------------------------- documents
def _row_to_doc(s: Session, row: m.DocumentRow) -> SourceDocument:
    chunks = s.scalars(select(m.ChunkRow).where(m.ChunkRow.doc_id == row.doc_id).order_by(m.ChunkRow.id)).all()
    data = dict(row.payload)
    data.update(
        doc_id=row.doc_id,
        gate_decision=row.gate_decision,
        tier=row.tier,
        chunks=[Chunk(chunk_id=c.chunk_id, start=c.start, end=c.end, page=c.page) for c in chunks],
    )
    return SourceDocument.model_validate(data)


def save_document(s: Session, doc: dict) -> tuple[SourceDocument, bool]:
    """Insert unless an identical content hash exists (dedup). Returns (doc, created)."""
    existing = s.scalar(select(m.DocumentRow).where(m.DocumentRow.content_hash == doc["content_hash"]))
    if existing:
        return _row_to_doc(s, existing), False
    row = m.DocumentRow(
        doc_id="pending",
        content_hash=doc["content_hash"],
        ticker=doc.get("ticker"),
        tier=doc["tier"],
        kind=doc.get("kind", "news"),
        gate_decision="pending",
        published_at=doc.get("published_at"),
        fetched_at=doc["fetched_at"],
        is_fallback=doc.get("is_fallback", False),
        payload={},
    )
    s.add(row)
    s.flush()
    row.doc_id = f"D{row.id}"
    payload = {k: v for k, v in doc.items() if k != "chunks"}
    payload["doc_id"] = row.doc_id
    sd = SourceDocument.model_validate({**payload, "chunks": doc.get("chunks", [])})
    row.payload = sd.model_dump(mode="json", exclude={"chunks"})
    for c in sd.chunks:
        s.add(m.ChunkRow(doc_id=row.doc_id, chunk_id=c.chunk_id, start=c.start, end=c.end, page=c.page))
    s.flush()
    return sd, True


def get_document(s: Session, doc_id: str) -> SourceDocument | None:
    row = s.scalar(select(m.DocumentRow).where(m.DocumentRow.doc_id == doc_id))
    return _row_to_doc(s, row) if row else None


def set_gate(
    s: Session,
    doc_id: str,
    decision: str,
    sanitised_text: str | None = None,
    tier: int | None = None,
    eligible: bool = False,
    reasons: list[str] | None = None,
) -> None:
    row = s.scalar(select(m.DocumentRow).where(m.DocumentRow.doc_id == doc_id))
    if not row:
        return
    row.gate_decision = decision
    row.sanitised_text = sanitised_text
    payload = dict(row.payload)
    # `tier` is derived from the URL's domain and is NEVER overwritten (otherwise a one-off upgrade would be trusted forever).
    payload.update(
        eligible=eligible,
        gate_reasons=reasons or [],
        gate_decision=decision,
        effective_tier=tier if tier is not None and tier != row.tier else None,
    )
    row.payload = payload  # reassign so SQLAlchemy sees the JSON change


def get_sanitised(s: Session, doc_id: str) -> str | None:
    row = s.scalar(select(m.DocumentRow).where(m.DocumentRow.doc_id == doc_id))
    return row.sanitised_text if row else None


def recent_documents(
    s: Session, ticker: str | None = None, days: int = 14, include_macro: bool = True
) -> list[SourceDocument]:
    cutoff = utcnow() - timedelta(days=days)
    q = select(m.DocumentRow).where(m.DocumentRow.fetched_at >= cutoff)
    rows = s.scalars(q.order_by(m.DocumentRow.id.desc())).all()
    out = []
    for r in rows:
        if ticker and r.ticker not in (ticker, None) and not (include_macro and r.kind == "macro"):
            continue
        out.append(_row_to_doc(s, r))
    return out


def all_documents(s: Session) -> list[SourceDocument]:
    return [_row_to_doc(s, r) for r in s.scalars(select(m.DocumentRow).order_by(m.DocumentRow.id.desc()))]


# ---------------------------------------------------------------- claims
def save_claims(s: Session, claims: list[Claim], ticker: str | None) -> None:
    for c in claims:
        s.merge(
            m.ClaimRow(
                claim_id=c.claim_id,
                doc_id=c.citation.doc_id,
                ticker=ticker,
                status=c.status,
                payload=c.model_dump(mode="json"),
            )
        )


def delete_claims_for_doc(s: Session, doc_id: str) -> None:
    s.execute(delete(m.ClaimRow).where(m.ClaimRow.doc_id == doc_id))


def claims_for_doc(s: Session, doc_id: str) -> list[Claim]:
    rows = s.scalars(select(m.ClaimRow).where(m.ClaimRow.doc_id == doc_id)).all()
    return [Claim.model_validate(r.payload) for r in rows]


def claims_for_docs(s: Session, doc_ids: list[str]) -> list[Claim]:
    if not doc_ids:
        return []
    rows = s.scalars(select(m.ClaimRow).where(m.ClaimRow.doc_id.in_(doc_ids))).all()
    return [Claim.model_validate(r.payload) for r in rows]


# ---------------------------------------------------------------- flags
def save_flags(s: Session, run_id: str | None, flags: list[IntegrityFlag]) -> None:
    for f in flags:
        s.add(m.FlagRow(run_id=run_id, doc_id=f.doc_id, reason_code=f.reason_code, payload=f.model_dump(mode="json")))


def clear_flags_for_doc(s: Session, doc_id: str) -> None:
    s.execute(delete(m.FlagRow).where(m.FlagRow.doc_id == doc_id))


def flags_for_docs(s: Session, doc_ids: list[str]) -> list[IntegrityFlag]:
    rows = s.scalars(select(m.FlagRow).where(m.FlagRow.doc_id.in_(doc_ids)).order_by(m.FlagRow.id.desc())).all()
    return [IntegrityFlag.model_validate(r.payload) for r in rows]


# ---------------------------------------------------------------- runs, forecasts
def save_run(
    s: Session,
    run_id: str,
    ticker: str | None,
    kind: str,
    payload: dict,
    gate: str | None = None,
    delta: float | None = None,
) -> None:
    s.merge(
        m.RunRow(
            run_id=run_id,
            started_at=utcnow(),
            ticker=ticker,
            kind=kind,
            gate_decision=gate,
            delta_pts=delta,
            payload=payload,
        )
    )


def list_runs(s: Session, limit: int = 30) -> list[m.RunRow]:
    return list(s.scalars(select(m.RunRow).order_by(m.RunRow.started_at.desc()).limit(limit)))


def get_run(s: Session, run_id: str) -> m.RunRow | None:
    return s.get(m.RunRow, run_id)


def latest_run_id(s: Session) -> str | None:
    row = s.scalar(select(m.ForecastRow).order_by(m.ForecastRow.id.desc()).limit(1))
    return row.run_id if row else None


def save_forecast(s: Session, f: Forecast, debate: Debate | None) -> None:
    s.add(
        m.ForecastRow(
            run_id=f.run_id,
            ticker=f.ticker,
            as_of=f.as_of.replace(tzinfo=None),
            payload=f.model_dump(mode="json"),
            debate=debate.model_dump(mode="json") if debate else None,
        )
    )


def latest_forecast(s: Session, ticker: str) -> Forecast | None:
    row = s.scalar(
        select(m.ForecastRow).where(m.ForecastRow.ticker == ticker).order_by(m.ForecastRow.id.desc()).limit(1)
    )
    return Forecast.model_validate(row.payload) if row else None


def latest_debate(s: Session, ticker: str, run_id: str | None = None) -> Debate | None:
    q = select(m.ForecastRow).where(m.ForecastRow.ticker == ticker)
    if run_id:
        q = q.where(m.ForecastRow.run_id == run_id)
    row = s.scalar(q.order_by(m.ForecastRow.id.desc()).limit(1))
    return Debate.model_validate(row.debate) if row and row.debate else None


def forecasts_for_run(s: Session, run_id: str) -> list[Forecast]:
    rows = s.scalars(select(m.ForecastRow).where(m.ForecastRow.run_id == run_id)).all()
    return [Forecast.model_validate(r.payload) for r in rows]


def latest_forecasts(s: Session) -> dict[str, Forecast]:
    out: dict[str, Forecast] = {}
    for row in s.scalars(select(m.ForecastRow).order_by(m.ForecastRow.id)):
        out[row.ticker] = Forecast.model_validate(row.payload)
    return out


# ---------------------------------------------------------------- feed items, positions
def save_feed_item(s: Session, item: FeedItemIn, doc_id: str | None) -> FeedItem:
    fi = FeedItem(**item.model_dump(), item_id=new_id("F"), doc_id=doc_id, created_at=utcnow())
    s.add(
        m.FeedItemRow(
            item_id=fi.item_id,
            created_at=fi.created_at,
            doc_id=doc_id,
            payload=fi.model_dump(mode="json", exclude={"text"}),
        )
    )
    return fi


def feed_items(s: Session, since: datetime | None = None) -> list[m.FeedItemRow]:
    q = select(m.FeedItemRow).order_by(m.FeedItemRow.created_at.desc())
    if since:
        q = q.where(m.FeedItemRow.created_at >= since)
    return list(s.scalars(q))


def replace_positions(s: Session, rows: list[tuple[str, int, float]]) -> None:
    s.execute(delete(m.PositionRow))
    for t, qty, entry in rows:
        s.add(m.PositionRow(ticker=t, qty=qty, entry_price=entry, updated_at=utcnow()))


def get_positions(s: Session) -> list[m.PositionRow]:
    return list(s.scalars(select(m.PositionRow)))
