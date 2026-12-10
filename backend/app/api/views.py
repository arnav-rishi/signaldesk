"""Read models for the Evidence and Integrity pages."""

from __future__ import annotations

from pydantic import BaseModel

from app.schemas import Claim, IntegrityFlag, IntegrityReport, SanitisedDoc, SourceDocument
from app.store import models as m
from app.store import repo
from app.store.db import session_scope


class EvidenceView(BaseModel):
    ticker: str
    documents: list[SourceDocument]
    claims: list[Claim]
    drafted: int
    dropped: int
    dropped_reasons: list[str]
    sources: list[str]


def evidence_view(ticker: str) -> EvidenceView:
    with session_scope() as s:
        docs = [d for d in repo.recent_documents(s, ticker, days=14) if d.gate_decision != "quarantined"]
        ids = [d.doc_id for d in docs]
        rows = s.query(m.ClaimRow).filter(m.ClaimRow.doc_id.in_(ids)).all() if ids else []
        allc = [Claim.model_validate(r.payload) for r in rows]
    kept = [c for c in allc if c.status != "unsupported"]
    dropped = [c for c in allc if c.status == "unsupported"]
    by_doc = {d.doc_id: d for d in docs}
    for c in kept:
        d = by_doc.get(c.citation.doc_id)
        if d:
            c.eligible, c.tier = d.eligible and d.gate_decision == "accepted", d.effective_tier or d.tier
    docs.sort(key=lambda d: (d.tier, -(d.published_at or d.fetched_at).timestamp()))
    srcs = sorted({d.publisher for d in docs})
    return EvidenceView(
        ticker=ticker,
        documents=docs,
        claims=sorted(kept, key=lambda c: (c.tier, c.claim_id)),
        drafted=len(allc),
        dropped=len(dropped),
        dropped_reasons=[f"{c.claim_id}: {c.drop_reason}" for c in dropped][:30],
        sources=srcs,
    )


def integrity_view(run: str, ticker: str | None) -> IntegrityReport:
    with session_scope() as s:
        docs = repo.recent_documents(s, ticker, days=14) if ticker else repo.all_documents(s)
        ids = [d.doc_id for d in docs]
        flags: list[IntegrityFlag] = repo.flags_for_docs(s, ids) if ids else []
    quarantined = [d for d in docs if d.gate_decision == "quarantined"]
    sanitised = [d for d in docs if d.gate_decision == "sanitised"]
    inj = sum(
        1
        for f in flags
        if f.status == "sanitised" and f.reason_code.startswith(("INJECTION_", "INSTRUCTION_", "ROLEPLAY", "TOOL_CALL"))
    )
    san_docs = [
        SanitisedDoc(doc_id=d.doc_id, title=d.title, text=d.text[:4000], hidden_spans=d.hidden_spans) for d in sanitised
    ]
    return IntegrityReport(
        run_id=run,
        ingested=len(docs),
        accepted=sum(1 for d in docs if d.gate_decision == "accepted"),
        quarantined=len(quarantined),
        injections_blocked=len({f.doc_id for f in flags if f.status == "sanitised"}) if inj else 0,
        flags=flags,
        sanitised_docs=san_docs,
    )
