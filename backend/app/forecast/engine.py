"""Forecast engine: pure Python. posterior_logit = prior_logit + sum(clamped shifts).

Rules (CLAUDE.md rule 3): each shift is clamped to +/-0.4, the running total to +/-1.0, and the final
probability is clipped to [0.05, 0.95]. A shift must cite claim_ids that are verified AND eligible
(corroboration rule); shifts citing nothing valid are discarded. The LLM only proposes - this module decides.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime

from app.schemas import Claim, Forecast, Shift

MAX_SHIFT = 0.4
MAX_TOTAL = 1.0
P_MIN, P_MAX = 0.05, 0.95
Z80 = 1.2816
DEFAULT_LOGIT_SD = 0.45


def logit(p: float) -> float:
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def sigmoid(x: float) -> float:
    return 1 / (1 + math.exp(-x))


def clip_p(p: float) -> float:
    return min(max(p, P_MIN), P_MAX)


@dataclass
class ProposedShift:
    claim_ids: list[str]
    delta: float
    reason: str


def usable_claim_ids(claims: Iterable[Claim]) -> set[str]:
    """Only supported, corroboration-eligible claims may move a forecast."""
    return {c.claim_id for c in claims if c.status == "supported" and c.eligible}


def apply_shifts(proposed: list[ProposedShift], usable: set[str]) -> list[Shift]:
    """Validate, clamp each to +/-MAX_SHIFT, then clamp the running total to +/-MAX_TOTAL."""
    out: list[Shift] = []
    total = 0.0
    for sh in proposed:
        ids = [c for c in dict.fromkeys(sh.claim_ids) if c in usable]
        raw = float(sh.delta) if math.isfinite(sh.delta) else 0.0
        if not ids:
            out.append(
                Shift(
                    claim_ids=[],
                    raw_delta=raw,
                    clamped_delta=0.0,
                    reason=f"Discarded: no verified, corroborated claim backs it. {sh.reason}".strip(),
                )
            )
            continue
        d = max(-MAX_SHIFT, min(MAX_SHIFT, raw))
        room = (MAX_TOTAL - total) if d > 0 else (-MAX_TOTAL - total)
        d = min(d, room) if d > 0 else max(d, room)
        total += d
        out.append(Shift(claim_ids=ids, raw_delta=raw, clamped_delta=round(d, 6), reason=sh.reason))
    return out


def interval(p_logit: float, sd: float, disagreement: float = 0.0) -> tuple[float, float]:
    s = sd * (1 + 0.5 * min(max(disagreement, 0.0), 1.0))
    lo, hi = sigmoid(p_logit - Z80 * s), sigmoid(p_logit + Z80 * s)
    return round(max(lo, 0.01), 4), round(min(hi, 0.99), 4)


def confidence_label(low: float, high: float, n_evidence: int, disagreement: float) -> str:
    width = high - low
    score = (width < 0.22) + (n_evidence >= 3) + (disagreement < 0.35)
    return "high" if score == 3 else "medium" if score == 2 else "low"


def build_forecast(
    run_id: str,
    ticker: str,
    prior_p: float,
    proposed: list[ProposedShift],
    claims: list[Claim],
    disagreement: float = 0.0,
    logit_sd: float = DEFAULT_LOGIT_SD,
    horizon_days: int = 20,
    as_of: datetime | None = None,
) -> Forecast:
    shifts = apply_shifts(proposed, usable_claim_ids(claims))
    prior_p = clip_p(prior_p)
    plogit = logit(prior_p) + sum(s.clamped_delta for s in shifts)
    post = round(clip_p(sigmoid(plogit)), 4)
    low, high = interval(plogit, logit_sd, disagreement)
    low, high = min(low, post), max(high, post)
    n_ev = len({c for s in shifts for c in s.claim_ids})
    return Forecast(
        run_id=run_id,
        ticker=ticker,
        horizon_days=horizon_days,
        prior_p=round(prior_p, 4),
        posterior_p=post,
        interval_low=low,
        interval_high=high,
        confidence=confidence_label(low, high, n_ev, disagreement),  # type: ignore[arg-type]
        shifts=shifts,
        as_of=as_of or datetime.now(UTC),
    )
