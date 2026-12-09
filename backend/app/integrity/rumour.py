"""Rumour classifier: coordinated hype, guaranteed-return language, price-target promises, and
unverified allegations. Deterministic; the LLM classifier may only ADD to what this finds."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.integrity.textutil import fold, jaccard, shingles

GUARANTEED = re.compile(
    r"guarantee[ds]?\s+(returns?|profits?|gains?|income|doubling)|(returns?|profits?|gains?)\s+(are\s+)?guarantee[ds]?|"
    r"risk[\s\-]*free\s+(returns?|profits?|trade|investment|gains?)|assured\s+(returns?|profits?)|100\s*%\s*(safe|sure|certain|guarantee|profit)|"
    r"double\s+your\s+(money|investment)|sure[\s\-]*shot|can'?t\s+lose|no\s+risk\s+at\s+all|zero\s+risk|certain\s+to\s+(rise|double|multiply)"
)
_PROMISE_VERB = r"(will|going\s+to|set\s+to|certain\s+to|sure\s+to|definitely|surely)\s+(hit|touch|reach|cross|surge\s+to|go\s+to|rally\s+to|soar\s+to)"
PRICE_PROMISE = re.compile(
    _PROMISE_VERB + r"\s*(rs\.?|₹|inr|\$)\s*\d"  # a price with a currency marker
    r"|(stock|share|shares|price|nifty|sensex|target)\b.{0,40}" + _PROMISE_VERB + r"\s*\d"  # or a market-price context
    r"|(will|going\s+to|certain\s+to|sure\s+to|definitely|surely)\s+(double|triple|10x|5x)"
    r"|target\s+(price\s+)?(of\s+)?(rs\.?|₹|inr)?\s*\d[\d,]*\s*(is\s+)?(guaranteed|confirmed|sure|certain)"
    r"|(guaranteed|confirmed|sure|certain)\s+target|(next|in)\s+\d+\s+(days?|weeks?)\s+.{0,30}(rs\.?|₹)\s*\d"
)
ALLEGATION_TERMS = re.compile(
    r"\b(fraud|scam|ponzi|raid(s|ed)?|probe|investigation|insolven\w+|default(s|ed)?|bankrupt\w*|money\s+laundering|"
    r"arrest\w*|siphon\w*|embezzl\w+|accounting\s+irregularit\w+|whistle\s*blower|cbi|ed\s+raid|forensic\s+audit|"
    r"misappropriat\w+|shell\s+compan\w+|licen[cs]e\s+(cancel\w+|revok\w+))\b"
)
UNSOURCED = re.compile(
    r"\b(anonymous\w*|sources?\s+(say|said|claim|told)|unconfirmed|rumou?rs?|hearing\s+that|i\s+heard|viral|forwarded|"
    r"tomorrow|breaking|exclusive|leaked|insider|allegedly|reportedly|claims?\s+that|whatsapp|telegram|don'?t\s+tell\s+anyone|"
    r"sell\s+before|exit\s+now|dump\s+now|before\s+it'?s\s+too\s+late)\b"
)
HYPE_TERMS = re.compile(
    r"(🚀|\bmoon(ing|shot)?\b|\bjackpot\b|\blast\s+chance\b|\bbuy\s+now\b|\bload\s+up\b|\boperator\b|\bpump\b|\bmultibagger\b|"
    r"\bblast\b|\bunstoppable\b|\bexplosive\b|\bsecret\s+tip\b|\binsider\s+tip\b|\bsure\s+profit\b|\bto\s+the\s+moon\b)"
)


@dataclass(frozen=True)
class RumourHit:
    code: str
    start: int
    end: int


def _spans(pat: re.Pattern[str], text: str, code: str) -> list[RumourHit]:
    folded, idx = fold(text)
    return [RumourHit(code, idx[m.start()], idx[m.end() - 1] + 1) for m in pat.finditer(folded) if m.end() > m.start()]


def classify_single(text: str, tier: int) -> list[RumourHit]:
    """Per-document signals. An allegation is flagged when it is unsourced-sounding OR comes from Tier 3/4;
    corroboration (not this module) decides whether the flag is lifted."""
    hits = _spans(GUARANTEED, text, "GUARANTEED_RETURN") + _spans(PRICE_PROMISE, text, "PRICE_TARGET_PROMISE")
    allegs = _spans(ALLEGATION_TERMS, text, "UNVERIFIED_ALLEGATION")
    if allegs and (tier >= 3 or UNSOURCED.search(fold(text)[0])):
        hits += allegs[:1]
    if len(HYPE_TERMS.findall(fold(text)[0])) >= 2 and (hits or tier >= 3):
        hits.append(RumourHit("COORDINATED_HYPE", 0, min(len(text), 200)))
    return hits


@dataclass
class Post:
    key: str
    text: str
    tier: int
    publisher: str
    when: datetime | None


def coordinated_clusters(posts: list[Post], window_h: float = 12.0, sim: float = 0.55, min_size: int = 3) -> set[str]:
    """Keys of posts in a burst of >= min_size near-duplicates inside the window. Volume is never
    corroboration: however many copies exist, they count as ONE low-trust voice and are flagged."""
    sh = {p.key: shingles(p.text) for p in posts}
    flagged: set[str] = set()
    for p in posts:
        group = [p.key]
        for q in posts:
            if q.key == p.key:
                continue
            if jaccard(sh[p.key], sh[q.key]) < sim:
                continue
            if p.when and q.when and abs(p.when - q.when) > timedelta(hours=window_h):
                continue
            group.append(q.key)
        if len(group) >= min_size:
            flagged.update(group)
    return flagged
