"""Corroboration rule, enforced in code:

An item may move a forecast only if it comes from a Tier 1 source (exchange filing or regulator) or
two INDEPENDENT Tier 1/2 sources back it. Independent = different publishers AND no near-duplicate text.
Volume is never corroboration.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache

from app.ingest.tiers import host_of, lookalike_of
from app.integrity.rumour import ALLEGATION_TERMS
from app.integrity.textutil import content_tokens, fold, jaccard, overlap_coef, shingles

NEAR_DUP = 0.6
MATCH_OVERLAP = 0.4
MACRO_TERMS = re.compile(
    r"\b(repo|policy\s+rate|reverse\s+repo|mpc|monetary\s+policy|crr|slr|rate\s+(hike|cut)|interest\s+rate|inflation|cpi|gdp)\b"
)


@dataclass
class Candidate:
    """Minimal view of another document used for corroboration."""

    doc_id: str
    publisher: str
    tier: int
    text: str
    title: str = ""


@dataclass
class Corroboration:
    passes: bool
    codes: list[str] = field(default_factory=list)
    supporters: list[str] = field(default_factory=list)
    note: str = ""
    upgraded_tier: int | None = None


def _pub_key(c: Candidate | str) -> str:
    name = c if isinstance(c, str) else c.publisher
    h = host_of(name) if "." in name and " " not in name else name.lower()
    return re.sub(r"[^a-z0-9]", "", h.removeprefix("www."))


def independent(a_text: str, a_pub: str, b_text: str, b_pub: str) -> bool:
    if _pub_key(a_pub) == _pub_key(b_pub):
        return False
    return jaccard(shingles(a_text), shingles(b_text)) < NEAR_DUP


@lru_cache(maxsize=8192)
def numbers_in(text: str) -> frozenset[str]:
    """Numeric facts, with bps/percent unified so '25 bps', '25 basis points' and '0.25%' compare equal."""
    low = fold(text)[0]
    out: set[str] = set()
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(bps|bp|basis\s+points?)", low):
        out.add(f"{float(m.group(1)):g}bps")
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(%|per\s*cent|percent|percentage\s+points?)", low):
        v = float(m.group(1))
        out.add(f"{v:g}%")
        if v < 5:
            out.add(f"{v * 100:g}bps")
    return frozenset(out)


_UP = re.compile(r"\b(rais\w*|hik\w*|increas\w*|rais(e|ed|es)|lift\w*|higher|up)\b")
_DOWN = re.compile(r"\b(cut\w*|reduc\w*|lower\w*|decreas\w*|slash\w*|down)\b")


def _direction(text: str) -> str:
    up, down = bool(_UP.search(text)), bool(_DOWN.search(text))
    return "up" if up and not down else "down" if down and not up else ""


def matches_event(text_a: str, text_b: str) -> bool:
    """Same-event heuristic: enough shared content words, and no contradicting figures."""
    ta, tb = content_tokens(text_a), content_tokens(text_b)
    shared = ta & tb
    if len(shared) < 3 or overlap_coef(ta, tb) < MATCH_OVERLAP:
        return False
    da, db = _direction(fold(text_a)[0]), _direction(fold(text_b)[0])
    if da and db and da != db:  # opposite directions (hike vs cut, rises vs falls) never corroborate each other
        return False
    na, nb = numbers_in(text_a), numbers_in(text_b)
    bps_a = {n for n in na if n.endswith("bps")}
    bps_b = {n for n in nb if n.endswith("bps")}
    return not (bps_a and bps_b and not (bps_a & bps_b))


def corroborate(
    doc_text: str, doc_publisher: str, doc_tier: int, url: str, others: list[Candidate], self_id: str | None = None
) -> Corroboration:
    codes: list[str] = []
    host = host_of(url)
    if host and lookalike_of(host):
        codes.append("LOOKALIKE_DOMAIN")
    if doc_tier == 1:
        return Corroboration(True, [], [], "Tier 1 source (allow-listed regulator or exchange domain)")
    matched = [o for o in others if o.doc_id != self_id and matches_event(doc_text, o.text)]
    tier1 = [o for o in matched if o.tier == 1]
    if tier1:
        return Corroboration(
            True, codes, [o.doc_id for o in tier1], "Confirmed by a Tier 1 filing or release in the live feed", 1
        )
    trusted = [o for o in matched if o.tier <= 2]
    if doc_tier == 2:
        trusted = [Candidate("self", doc_publisher, 2, doc_text)] + trusted
    chosen: list[Candidate] = []
    for cand in trusted:
        if all(independent(cand.text, cand.publisher, c.text, c.publisher) for c in chosen):
            chosen.append(cand)
    if len(chosen) >= 2:
        return Corroboration(
            True, codes, [c.doc_id for c in chosen if c.doc_id != "self"], "Two independent Tier 1/2 sources agree"
        )
    if len(trusted) >= 2:
        codes.append("NON_INDEPENDENT_SOURCES")
    codes.append("NO_CORROBORATION")
    return Corroboration(False, codes, [], "No Tier 1 source and fewer than two independent Tier 1/2 sources")


def active_check(doc_text: str, tier1_pool: list[Candidate]) -> list[Candidate]:
    """Search the live Tier-1 feeds (RBI, SEBI, NSE) for an item matching this claim."""
    low = fold(doc_text)[0]
    is_macro = bool(MACRO_TERMS.search(low))
    is_allegation = bool(ALLEGATION_TERMS.search(low))
    if not (is_macro or is_allegation):
        return []
    hits = []
    for c in tier1_pool:
        if matches_event(doc_text, c.text + " " + c.title):
            hits.append(c)
        elif is_macro and MACRO_TERMS.search(fold(c.text + " " + c.title)[0]) and _macro_agrees(doc_text, c.text):
            hits.append(c)
    return hits


def _macro_agrees(claim: str, release: str) -> bool:
    """A rate claim matches a regulator release only if the release ANNOUNCES the same change: the key term, a matching
    size and the same direction all appear in one sentence (so a notice that merely mentions 'repo' does not count)."""
    cl = fold(claim)[0]
    key = next(
        (t for t in ("policy repo rate", "repo rate", "policy rate", "repo", "crr", "slr", "reverse repo") if t in cl),
        None,
    )
    want = {n for n in numbers_in(claim) if n.endswith("bps")}
    d = _direction(cl)
    if not key or not want or not d:
        return False
    for sent in re.split(r"(?<=[.!?])\s+|\n+", fold(release)[0]):
        if key.split()[-1] in sent and want & numbers_in(sent) and _direction(sent) == d:
            return True
    return False
