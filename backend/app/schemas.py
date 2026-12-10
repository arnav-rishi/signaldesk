"""Shared data contract. These pydantic models are the single source of truth for API types;
the frontend's src/types.ts is generated from them via OpenAPI (`make types`)."""

from __future__ import annotations

from datetime import datetime
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field

Tier = Literal[1, 2, 3, 4]
GateDecision = Literal["accepted", "quarantined", "sanitised", "pending"]
ClaimStatus = Literal["supported", "partial", "unsupported"]


class Model(BaseModel):
    """Base for every API model: fields with defaults are still `required` in the serialised schema, so the
    generated TypeScript types do not make them optional."""

    model_config = ConfigDict(json_schema_serialization_defaults_required=True)


class Company(Model):
    ticker: str
    name: str
    sector: str
    last_price: float | None = None
    change_pct: float | None = None
    price_source: str = ""


class LiveQuote(Model):
    price: float
    change_pct: float
    as_of: str  # exchange timestamp, IST
    source: str


class PriceSeries(Model):
    dates: list[str]
    stock: list[float]
    nifty: list[float]
    last_price: float
    live: LiveQuote | None = None


class Chunk(Model):
    chunk_id: str
    start: int
    end: int
    page: int | None = None


class HiddenSpan(Model):
    start: int
    end: int
    reason: str  # e.g. "pdf_tiny_font", "pdf_white_text", "css_hidden", "html_alt"


class SourceDocument(Model):
    doc_id: str
    title: str
    publisher: str
    url: str
    published_at: datetime | None = None
    fetched_at: datetime
    tier: Tier
    content_hash: str
    text: str
    chunks: list[Chunk] = Field(default_factory=list)
    is_fallback: bool = False
    ticker: str | None = None
    kind: Literal["news", "filing", "social", "document", "macro"] = "news"
    gate_decision: GateDecision = "accepted"
    eligible: bool = False  # may this document's claims move the forecast? (corroboration rule)
    gate_reasons: list[str] = Field(default_factory=list)
    hidden_spans: list[HiddenSpan] = Field(default_factory=list)
    effective_tier: Tier | None = None  # tier after a live-feed upgrade; `tier` always stays the domain-derived value
    origin: Literal["live", "user"] = "live"  # "user" = added through the feed form; never corroborates others


class Citation(Model):
    doc_id: str
    start: int
    end: int
    quote: str
    page: int | None = None
    paragraph: int | None = None


class Claim(Model):
    claim_id: str
    fact: str
    citation: Citation
    tier: Tier
    numbers: list[str] = Field(default_factory=list)
    status: ClaimStatus = "supported"
    drop_reason: str | None = None
    eligible: bool = False  # inherited from the source document's corroboration result
    verifier: list[str] = Field(default_factory=list)  # human-readable check results


class Shift(Model):
    claim_ids: list[str]
    raw_delta: float
    clamped_delta: float
    reason: str


class Forecast(Model):
    run_id: str
    ticker: str
    horizon_days: int = 20
    prior_p: float
    posterior_p: float
    interval_low: float
    interval_high: float
    confidence: Literal["low", "medium", "high"]
    shifts: list[Shift] = Field(default_factory=list)
    as_of: datetime
    headline: str = ""
    headline_hi: str = ""
    thesis: str = ""
    thesis_citations: list[str] = Field(default_factory=list)
    why_work: list[str] = Field(default_factory=list)
    why_fail: list[str] = Field(default_factory=list)
    change_mind: list[str] = Field(default_factory=list)
    verified_claims: int = 0
    drafted_claims: int = 0
    dropped_claims: list[str] = Field(default_factory=list)
    explain_en: str = ""
    explain_hi: str = ""
    thesis_hi: str = ""
    why_work_hi: list[str] = Field(default_factory=list)
    why_fail_hi: list[str] = Field(default_factory=list)
    change_mind_hi: list[str] = Field(default_factory=list)
    facts_hi: dict[str, str] = Field(
        default_factory=dict
    )  # claim_id -> Hindi rendering of the key facts shown on the Desk
    llm_available: bool = True


class AgentArgument(Model):
    arg_id: str
    agent: Literal["bull", "bear", "risk", "macro"]
    round: Literal["opening", "rebuttal"]
    text: str
    claim_ids: list[str]
    valid: bool = True
    stance: Literal["positive", "negative", "cautious", "neutral"] = "neutral"


class Verdict(Model):
    arg_id: str
    reason: str


class JudgeVerdict(Model):
    thesis: str
    accepted: list[Verdict] = Field(default_factory=list)
    rejected: list[Verdict] = Field(default_factory=list)
    proposed_shifts: list[Shift] = Field(default_factory=list)
    disagreement: float = 0.0
    final_p: float


class Debate(Model):
    run_id: str
    ticker: str
    arguments: list[AgentArgument]
    verdict: JudgeVerdict | None = None
    discarded_arguments: int = 0  # arguments dropped because a citation was not in the evidence ledger
    llm_available: bool = True


class IntegrityFlag(Model):
    item_id: str
    doc_id: str
    reason_code: str
    detected_by: Literal["scanner", "classifier", "rumour", "corroboration"]
    span: tuple[int, int] | None = None
    status: Literal["quarantined", "sanitised"]
    log_line: str
    source: str = ""
    title: str = ""
    snippet: str = ""


class SanitisedDoc(Model):
    doc_id: str
    title: str
    text: str
    hidden_spans: list[HiddenSpan]


class IntegrityReport(Model):
    run_id: str
    ingested: int
    accepted: int
    quarantined: int
    injections_blocked: int
    flags: list[IntegrityFlag]
    sanitised_docs: list[SanitisedDoc] = Field(default_factory=list)


class Position(Model):
    ticker: str
    sector: str
    qty: int
    weight: float
    entry_price: float
    last_price: float
    pnl_pct: float


class RiskLimit(Model):
    name: str
    current: float
    limit: float
    unit: str
    state: Literal["pass", "warn", "fail"]


class StressScenario(Model):
    name: str
    impact_pct: float
    assumption: str


class Portfolio(Model):
    positions: list[Position]
    cash_weight: float
    limits: list[RiskLimit]
    stress: list[StressScenario]
    capital: float
    sizing_notes: list[str] = Field(default_factory=list)


class TradeTicket(Model):
    ticker: str
    action: Literal["add", "reduce"]
    weight_pct: float = Field(gt=0, le=100)


class TradeCheck(Model):
    allowed: bool
    limits: list[RiskLimit]
    reasons: list[str]
    new_weight: float


class FeedItemIn(Model):
    type: Literal["news", "filing", "social", "document"] = "news"
    source_name: str = ""
    source_url: str = ""
    published_at: datetime | None = None
    text: str = Field(default="", max_length=200_000)
    ticker: str | None = None


class FeedItem(FeedItemIn):
    item_id: str
    doc_id: str | None = None
    created_at: datetime


class RunReason(Model):
    text: str
    claim_ids: list[str] = Field(default_factory=list)


class RunDiff(Model):
    run_id: str
    ticker: str
    prior_p: float
    posterior_p: float
    delta_pts: float
    gate_decision: GateDecision
    gate_reasons: list[str] = Field(default_factory=list)
    reasons: list[RunReason] = Field(default_factory=list)
    failed_checks: list[str] = Field(default_factory=list)
    portfolio_effect: str = ""
    log_lines: list[str] = Field(default_factory=list)
    step_timings: dict[str, int] = Field(default_factory=dict)
    item_id: str | None = None
    doc_id: str | None = None
    pending_verification: bool = False


class RunSummary(Model):
    run_id: str
    started_at: datetime
    ticker: str | None
    kind: str
    gate_decision: str | None = None
    delta_pts: float | None = None


class CalibrationPoint(Model):
    bin_low: float
    bin_high: float
    mean_predicted: float
    observed_freq: float
    count: int


class PastForecast(Model):
    ticker: str
    date: str
    predicted_p: float
    outcome: int


class Calibration(Model):
    brier: float
    naive_brier: float
    hit_rate: float
    n_predictions: int
    bins: list[CalibrationPoint]
    past: list[PastForecast]
    note: str
    generated_at: datetime | None = None


class RunMeta(Model):
    run_id: str | None
    started_at: datetime
    data_as_of: datetime | None
    is_fallback: bool
    cached_mode: bool
    llm_calls: int
    cache_hits: int
    est_cost: float
    llm_available: bool = True


T = TypeVar("T")


class Envelope(Model, Generic[T]):
    """Every API response is wrapped: data + RunMeta + disclaimer (en/hi)."""

    data: T
    meta: RunMeta
    disclaimer: str
    disclaimer_hi: str
