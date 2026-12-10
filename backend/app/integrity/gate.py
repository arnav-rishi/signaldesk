"""The trust gate. Decides, from rules rather than recognised text, what each document may do:

accepted     - clean; eligible to move the forecast only if it passes the corroboration rule
sanitised    - hidden/injected spans masked; clean remainder kept as low-tier context, never eligible
quarantined  - rumour / hype / unverified allegation / look-alike domain; never reaches the extractor
pending      - unverified and uncorroborated but not otherwise suspicious ("Pending verification")
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.ingest.tiers import host_of, lookalike_of
from app.integrity import corroboration as co
from app.integrity import relevance, rumour, scanner
from app.integrity.classifier import classify
from app.integrity.rumour import Post
from app.schemas import IntegrityFlag, SourceDocument

PROMO_CODES = {"GUARANTEED_RETURN", "PRICE_TARGET_PROMISE", "COORDINATED_HYPE"}


@dataclass
class GateResult:
    doc_id: str
    decision: str
    eligible: bool = False
    tier: int = 4
    codes: list[str] = field(default_factory=list)
    flags: list[IntegrityFlag] = field(default_factory=list)
    sanitised_text: str | None = None
    log_lines: list[str] = field(default_factory=list)
    supporters: list[str] = field(default_factory=list)
    note: str = ""
    pending_reason: str = ""


@dataclass
class _Pre:
    doc: SourceDocument
    hits: list[scanner.Hit]
    clean: str
    rum: list[rumour.RumourHit]
    injected: bool
    soft_masked: int = 0  # invisible text with no instruction in it: masked, not treated as an attack


def _doc_text(d: SourceDocument) -> str:
    return f"{d.title}\n{d.text}"


def _flag(
    doc: SourceDocument, code: str, by: str, span: tuple[int, int] | None, status: str, log_line: str
) -> IntegrityFlag:
    snippet = doc.text[span[0] : span[1]][:240] if span else ""
    return IntegrityFlag(
        item_id=doc.doc_id,
        doc_id=doc.doc_id,
        reason_code=code,
        detected_by=by,  # type: ignore[arg-type]
        span=span,
        status=status,
        log_line=log_line,
        source=doc.publisher,
        title=doc.title,  # type: ignore[arg-type]
        snippet=snippet,
    )


_SCAN_CACHE: dict[tuple, list[scanner.Hit]] = {}  # scan results are a pure function of the content


def _scan_cached(doc: SourceDocument) -> list[scanner.Hit]:
    key = (doc.content_hash, tuple((h.start, h.end) for h in doc.hidden_spans), len(doc.chunks))
    hit = _SCAN_CACHE.get(key)
    if hit is None:
        if len(_SCAN_CACHE) > 4000:
            _SCAN_CACHE.clear()
        hit = _SCAN_CACHE[key] = scanner.scan_document(doc.text, doc.chunks, doc.hidden_spans)
    return list(hit)


def _pre(doc: SourceDocument, use_classifier: bool) -> _Pre:
    hits = _scan_cached(doc)
    if (
        use_classifier and doc.origin == "user"
    ):  # live feeds get the deterministic scanner; the LLM layer guards user input
        hits = scanner.dedupe(hits + classify(doc.text))
    inj = scanner.injection_hits(hits)
    soft = [
        h
        for h in inj
        if h.code == "INJECTION_HIDDEN_TEXT"
        and not any(
            o is not h and o.code != "INJECTION_HIDDEN_TEXT" and o.start < h.end and o.end > h.start for o in inj
        )
    ]
    hard = [h for h in inj if h not in soft]
    clean = scanner.sanitise(doc.text, hits) if inj else doc.text
    rum = rumour.classify_single(clean, doc.tier)
    return _Pre(doc, [h for h in hits if h not in soft], clean, rum, bool(hard), sum(h.end - h.start for h in soft))


def evaluate_documents(docs: list[SourceDocument], use_classifier: bool = True) -> dict[str, GateResult]:
    pres = {d.doc_id: _pre(d, use_classifier) for d in docs}
    posts = [
        Post(d.doc_id, _doc_text(d), d.tier, d.publisher, d.published_at or d.fetched_at)
        for d in docs
        if d.tier >= 3 or rumour.HYPE_TERMS.search(d.text.lower())
    ]
    hype = rumour.coordinated_clusters(posts)
    pool: list[co.Candidate] = []
    for d in docs:
        p = pres[d.doc_id]
        promo = any(r.code in PROMO_CODES for r in p.rum)
        if d.origin == "live" and d.tier <= 2 and not p.injected and not promo and d.doc_id not in hype:
            pool.append(co.Candidate(d.doc_id, d.publisher, d.tier, _doc_text(d), d.title))
    tier1_pool = [c for c in pool if c.tier == 1]
    return {d.doc_id: _decide(pres[d.doc_id], d.doc_id in hype, pool, tier1_pool) for d in docs}


def _decide(p: _Pre, in_hype_cluster: bool, pool: list[co.Candidate], tier1_pool: list[co.Candidate]) -> GateResult:
    d = p.doc
    res = GateResult(d.doc_id, "accepted", tier=d.tier)
    if p.soft_masked:
        res.sanitised_text = p.clean
        res.log_lines.append(
            f"Masked {p.soft_masked} characters of invisible text in document {d.doc_id} (no instruction found)"
        )
    # 1. injection: sanitise, keep the clean remainder as low-tier context
    if p.injected:
        for h in scanner.injection_hits(p.hits):
            line = f"Ignored hidden instruction in document {d.doc_id}"
            res.flags.append(_flag(d, h.code, h.detected_by, (h.start, h.end), "sanitised", line))
        res.decision, res.sanitised_text, res.tier = "sanitised", p.clean, 4
        res.log_lines.append(f"Ignored hidden instruction in document {d.doc_id}")
        res.note = "Injection neutralised; clean text kept as low-tier context. It cannot move the forecast."
    if d.origin == "user" and not p.injected and not relevance.is_relevant(f"{d.title}\n{p.clean}"):
        res.decision, res.codes = "quarantined", ["OFF_TOPIC"]
        res.flags.append(
            _flag(
                d,
                "OFF_TOPIC",
                "corroboration",
                None,
                "quarantined",
                f"Ignored document {d.doc_id}: not about any covered company or market topic",
            )
        )
        res.log_lines.append(f"Ignored document {d.doc_id}: not about any covered company or market topic")
        res.note = "Off-topic: not market evidence, so it was kept out of the ledger and the forecast."
        return res
    codes = [(r.code, (r.start, r.end)) for r in p.rum]
    if in_hype_cluster and not any(c == "COORDINATED_HYPE" for c, _ in codes):
        codes.append(("COORDINATED_HYPE", (0, min(len(d.text), 200))))
    if d.tier == 1:
        codes = [(c, s) for c, s in codes if c != "UNVERIFIED_ALLEGATION"]
    host = host_of(d.url)
    fake_dom = lookalike_of(host)
    if fake_dom:
        codes.append(("LOOKALIKE_DOMAIN", (0, 0)))
    others = [c for c in pool if c.doc_id != d.doc_id]
    text = _doc_text(d)
    if any(c == "UNVERIFIED_ALLEGATION" for c, _ in codes):
        cor = co.corroborate(text, d.publisher, d.tier, d.url, others, d.doc_id)
        if not cor.passes:
            res.supporters = []
            checked = co.active_check(text, tier1_pool)
            if checked:
                cor = co.Corroboration(True, [], [c.doc_id for c in checked], "Matched in the live Tier 1 feed", 1)
        if cor.passes:
            codes = [(c, s) for c, s in codes if c != "UNVERIFIED_ALLEGATION"]
            res.supporters = cor.supporters
        else:
            codes += [(c, (0, 0)) for c in cor.codes if c in ("NO_CORROBORATION", "NON_INDEPENDENT_SOURCES")]
    quarantine = [(c, s) for c, s in codes if c in PROMO_CODES | {"UNVERIFIED_ALLEGATION", "LOOKALIKE_DOMAIN"}]
    if quarantine:
        seen: set[str] = set()
        for code, span in codes:
            if code in seen:
                continue
            seen.add(code)
            by = "rumour" if code in PROMO_CODES | {"UNVERIFIED_ALLEGATION"} else "corroboration"
            res.flags.append(
                _flag(d, code, by, span if span != (0, 0) else None, "quarantined", f"Quarantined {d.doc_id}: {code}")
            )
        res.decision, res.codes, res.eligible = "quarantined", sorted(seen), False
        res.log_lines.append(f"Quarantined document {d.doc_id}: {', '.join(sorted(seen))}")
        res.note = "Unverified. Kept out of the evidence ledger; forecast unchanged."
        return res
    if p.injected:
        res.codes = sorted({f.reason_code for f in res.flags})
        return res  # sanitised: never eligible
    # 2. clean document: eligibility via the corroboration rule
    cor = co.corroborate(text, d.publisher, d.tier, d.url, others, d.doc_id)
    if not cor.passes and d.tier >= 2:
        found = co.active_check(text, tier1_pool)
        if found:
            cor = co.Corroboration(True, [], [c.doc_id for c in found], "Matched a Tier 1 release in the live feed", 1)
    res.eligible = cor.passes
    res.supporters = cor.supporters
    res.note = cor.note
    if cor.upgraded_tier:
        res.tier = cor.upgraded_tier
    if not cor.passes:
        res.codes = [c for c in cor.codes if c != "LOOKALIKE_DOMAIN"]
        if d.tier >= 3:
            res.decision = "pending"
            res.pending_reason = "Pending verification: no Tier 1 source and no two independent trusted sources yet."
            res.log_lines.append(f"Pending verification for document {d.doc_id}")
    return res
