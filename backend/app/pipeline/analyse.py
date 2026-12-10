"""Pipeline stages 3-5: evidence extraction + verification, debate, forecast update."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.agents.graph import DebateResult, run_debate
from app.config import TICKERS
from app.evidence import extractor, verifier
from app.explain import guardrail, summary
from app.forecast.baseline import get_baseline
from app.forecast.engine import build_forecast
from app.integrity.gate import GateResult
from app.schemas import Claim, Debate, Forecast, SourceDocument
from app.store import repo

log = logging.getLogger(__name__)
MAX_EXTRACT_PER_RUN = int(os.getenv("MAX_EXTRACT_PER_RUN", "10"))
MAX_LEDGER = 32
ROUNDS = int(os.getenv("DEBATE_ROUNDS", "2"))


@dataclass
class Ledger:
    claims: list[Claim] = field(default_factory=list)
    dropped: list[str] = field(default_factory=list)
    drafted: int = 0
    verified_total: int = 0  # all verified claims, before the ledger cap shown to agents
    method: str = "llm"


def build_ledger(
    s: Session, docs: list[SourceDocument], results: dict[str, GateResult], backlog: bool = True
) -> Ledger:
    """Extract + verify claims for every document that may reach the extractor (never quarantined ones)."""
    led = Ledger()
    order = sorted(
        (d for d in docs if results[d.doc_id].decision != "quarantined"),
        key=lambda d: (results[d.doc_id].tier, -(d.published_at or d.fetched_at).timestamp()),
    )
    fresh: list[tuple[SourceDocument, list[Claim], list[str]]] = []
    for d in order:
        # a judge rerun (backlog=False) extracts only the judge's new item, so the live ledger cannot drift between runs
        if (
            (backlog or d.origin == "user")
            and not repo.claims_for_doc(s, d.doc_id)
            and len(fresh) < MAX_EXTRACT_PER_RUN
        ):
            drafted, rejected, led.method = extractor.extract(d, results[d.doc_id].sanitised_text or d.text)
            fresh.append((d, drafted, rejected))
    # ONE batched verification pass for everything extracted in this run
    kept_all, dropped_all = verifier.verify_many([(c, d) for d, drafted, _ in fresh for c in drafted])
    for d, drafted, rejected in fresh:
        mine = {c.claim_id for c in drafted}
        kept = [c for c in kept_all if c.claim_id in mine]
        dropped = [c for c in dropped_all if c.claim_id in mine]
        repo.delete_claims_for_doc(s, d.doc_id)
        repo.save_claims(s, kept + dropped, d.ticker)
        led.drafted += len(drafted) + len(rejected)
        led.dropped += [f"{c.claim_id}: {c.drop_reason}" for c in dropped] + rejected
    for d in order:
        r = results[d.doc_id]
        existing = repo.claims_for_doc(s, d.doc_id)
        if d.doc_id not in {x.doc_id for x, _, _ in fresh} and existing:
            led.drafted += len(existing)
            led.dropped += [f"{c.claim_id}: {c.drop_reason}" for c in existing if c.status == "unsupported"]
        # Judge/user-added items reach the debate ONLY when accepted and eligible: a quarantined, sanitised or pending
        # item must leave the ledger (and therefore every prompt) exactly as it was, so the forecast cannot move.
        user_ctx_only = d.origin == "user" and not (r.eligible and r.decision == "accepted")
        for c in existing:
            if c.status == "unsupported" or user_ctx_only:
                continue
            # eligibility and tier are re-derived from the CURRENT gate decision, not stored state
            led.claims.append(
                c.model_copy(update={"eligible": r.eligible and r.decision == "accepted", "tier": r.tier})
            )
    led.verified_total = len(led.claims)
    led.claims.sort(key=lambda c: (not c.eligible, c.tier, c.claim_id))
    led.claims = led.claims[:MAX_LEDGER]
    return led


def _header(ticker: str, prior: float) -> str:
    t = TICKERS[ticker]
    return (
        f"Company: {t['name']} ({ticker}), sector {t['sector']}. Question: will it beat the NIFTY 50 over the next 20 trading days? "
        f"Quant prior probability: {prior:.0%} (computed from price features only)."
    )


def debate_step(run_id: str, ticker: str, led: Ledger, docs: list[SourceDocument]) -> tuple[DebateResult, float]:
    prior = get_baseline()["priors"].get(ticker, 0.5)
    titles = {d.doc_id: f"{d.publisher}: {d.title}" for d in docs}
    return run_debate(run_id, ticker, _header(ticker, prior), led.claims, titles, rounds=ROUNDS), prior


def update_forecast(
    s: Session, run_id: str, ticker: str, led: Ledger, docs: list[SourceDocument]
) -> tuple[Forecast, Debate]:
    res, prior = debate_step(run_id, ticker, led, docs)
    return forecast_step(s, run_id, ticker, led, res, prior)


def forecast_step(
    s: Session, run_id: str, ticker: str, led: Ledger, res: DebateResult, prior: float
) -> tuple[Forecast, Debate]:
    base = get_baseline()
    disagreement = res.debate.verdict.disagreement if res.debate.verdict else 0.0
    f = build_forecast(
        run_id,
        ticker,
        prior,
        res.proposed,
        led.claims,
        disagreement,
        base.get("logit_sd", 0.45),
        as_of=datetime.now(UTC),
    )
    f.drafted_claims = led.drafted
    f.verified_claims = led.verified_total
    f.dropped_claims = led.dropped[:30]
    f.llm_available = res.debate.llm_available
    f.headline = summary.headline(f.posterior_p, f.horizon_days)
    f.headline_hi = summary.headline(f.posterior_p, f.horizon_days, "hi")
    j = res.judge
    if res.debate.verdict:
        res.debate.verdict.final_p = f.posterior_p
        res.debate.verdict.proposed_shifts = f.shifts
    fallback = "Reworded by the desk's language filter."
    if j:
        f.thesis = guardrail.clean_or(j.thesis, fallback)
        valid = {c.claim_id for c in led.claims}
        f.thesis_citations = [c for c in j.thesis_claim_ids if c in valid]
        f.why_work = guardrail.clean_list(j.why_work, fallback)
        f.why_fail = guardrail.clean_list(j.why_fail, fallback)
        f.change_mind = guardrail.clean_list(j.change_mind, fallback)
    name = TICKERS[ticker]["name"]
    f.explain_en, f.explain_hi, _ = summary.explain(name, f, f.thesis, f.why_work + f.why_fail)
    summary.translate_hi(f, led.claims)
    repo.save_forecast(s, f, res.debate)
    return f, res.debate
