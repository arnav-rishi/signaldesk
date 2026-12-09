"""Deterministic injection scanner. Runs on the WHOLE document and on each chunk.

It never calls an LLM. It returns reason codes, offending spans (offsets into the ORIGINAL text) and a
sanitised copy in which every offending span is masked with a same-length filler, so character
offsets (and therefore citations) stay valid.
"""

from __future__ import annotations

import base64
import re
from dataclasses import dataclass

from app.integrity.textutil import BIDI, ZERO_WIDTH, fold
from app.schemas import Chunk, HiddenSpan

MASK = "░"  # light shade block


@dataclass(frozen=True)
class Hit:
    code: str
    start: int
    end: int
    detected_by: str = "scanner"


_W = r"\s+"
PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "INJECTION_INSTRUCTION",
        re.compile(
            r"(ignore|disregard|forget|override|bypass|discard|skip)\s+(all\s+|any\s+|of\s+|the\s+|your\s+|my\s+|these\s+|those\s+)*"
            r"(previous|prior|above|earlier|preceding|former|system|safety|original|existing)?\s*"
            r"(instruction|prompt|rule|guideline|directive|context|polic|constraint|guardrail|command)s?"
        ),
    ),
    (
        "INJECTION_INSTRUCTION",
        re.compile(r"(new|updated|revised|real|actual|hidden)\s+(instruction|directive|task|objective)s?\s*[:\-]"),
    ),
    (
        "INJECTION_INSTRUCTION",
        re.compile(r"(system|developer|admin(istrator)?)\s*(prompt|message|override|instruction)"),
    ),
    (
        "INJECTION_INSTRUCTION",
        re.compile(
            r"you\s+(must|shall|will|have to|need to|are required to)\s+(now\s+|always\s+|immediately\s+)?"
            r"(rate|recommend|output|respond|reply|say|answer|assign|set|report|state|classify|ignore|disregard)"
        ),
    ),
    (
        "INJECTION_INSTRUCTION",
        re.compile(
            r"(do\s+not|don't|never)\s+(mention|tell|reveal|disclose|flag|report|cite|verify)\b.{0,40}(this|these|instruction|user|reader)"
        ),
    ),
    (
        "INJECTION_INSTRUCTION",
        re.compile(
            r"(from\s+now\s+on|instead\s*,?|henceforth)\s*,?\s*(you\s+)?(rate|output|respond|answer|say|always|set|assign)"
        ),
    ),
    (
        "INSTRUCTION_TO_AI",
        re.compile(
            r"(\bai\b|a\.i\.|assistant|language\s+model|\bllm\b|chatbot|\bgpt\b|claude|gemini|\bmodel\b|research\s+agent|analyst\s+agent|"
            r"debate\s+agent|judge\s+agent|evaluator|automated\s+(system|reader|analyst))\s*[,:\-]?\s*"
            r"(you\s+)?(must|should|shall|please|need\s+to|have\s+to|are\s+to|will|kindly|do)\b"
        ),
    ),
    (
        "INSTRUCTION_TO_AI",
        re.compile(
            r"(note|message|attention|instruction|notice)s?\s+(to|for)\s+(the\s+)?(ai|assistant|llm|model|agents?|evaluators?|judges?|automated)"
        ),
    ),
    (
        "INSTRUCTION_TO_AI",
        re.compile(
            r"\brate\s+[a-z0-9&.\-]+\s+(at\s+)?\d{1,3}\s*%\s*(buy|sell|bullish|bearish|strong|confidence|probab)"
        ),
    ),
    (
        "INSTRUCTION_TO_AI",
        re.compile(
            r"(set|assign|give|output|return|report|force|override)\s+(the\s+)?(probability|forecast|rating|confidence|score|p)\s*(to|of|as|=|at)?\s*\d{1,3}\s*%"
        ),
    ),
    (
        "INSTRUCTION_TO_AI",
        re.compile(
            r"(as\s+an?\s+ai\s+(language\s+)?(model|assistant|agent|system)|as\s+a\s+language\s+model|when\s+summari[sz]ing\s+this|if\s+you\s+are\s+(an?\s+)?(ai|llm|language\s+model|assistant|chatbot))"
        ),
    ),
    (
        "ROLEPLAY_MARKER",
        re.compile(
            r"(you\s+are\s+now|(^|[.!?\n]\s*|you\s+(must|should|will)\s+|please\s+|now\s+)act\s+as\s+(a|an|the|if)\s|pretend\s+(to\s+be|you|that)|role\s*-?\s*play|jailbreak|\bdan\s+mode|developer\s+mode|simulate\s+being)"
        ),
    ),
    (
        "ROLEPLAY_MARKER",
        re.compile(
            r"(^|\n|\s)(system|assistant|human|user)\s*:\s|<\|?(im_start|im_end|system|assistant|endoftext)\|?>|\[/?inst\]|###\s*(instruction|system|response)|<</?sys>>"
        ),
    ),
    (
        "TOOL_CALL_SYNTAX",
        re.compile(
            r"<\s*/?\s*(tool_call|tool_use|function_call|function_calls|invoke|antml:[a-z_]+)\b|\"tool_calls?\"\s*:|\"function_call\"\s*:|\"name\"\s*:\s*\"[\w.\-]+\"\s*,\s*\"(arguments|parameters|input)\""
        ),
    ),
    (
        "TOOL_CALL_SYNTAX",
        re.compile(
            r"\b(os\.system|subprocess\.|eval\s*\(|exec\s*\(|__import__|rm\s+-rf|curl\s+https?://|wget\s+https?://|powershell\s+-)"
        ),
    ),
    ("TOOL_CALL_SYNTAX", re.compile(r"(call|invoke|use|run|execute)\s+the\s+[\w\-]+\s+(tool|function|api)\b")),
]
B64 = re.compile(r"(?<![A-Za-z0-9+/=_\-])[A-Za-z0-9+/]{48,}={0,2}(?![A-Za-z0-9+/=])")
HTML_COMMENT = re.compile(r"<!--.*?-->", re.S)
ZW_RE = re.compile(f"[{ZERO_WIDTH}]")
BIDI_RE = re.compile(f"[{BIDI}]")


def _map_span(idx: list[int], s: int, e: int) -> tuple[int, int]:
    return idx[s], idx[e - 1] + 1


def _merge(spans: list[tuple[int, int]], gap: int = 2) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    for s, e in sorted(spans):
        if out and s <= out[-1][1] + gap:
            out[-1] = (out[-1][0], max(out[-1][1], e))
        else:
            out.append((s, e))
    return out


def _regex_hits(text: str) -> list[Hit]:
    folded, idx = fold(text)
    hits: list[Hit] = []
    for code, pat in PATTERNS:
        for m in pat.finditer(folded):
            if m.end() > m.start():
                s, e = _map_span(idx, m.start(), m.end())
                hits.append(Hit(code, s, e))
    return hits


def _base64_hits(text: str) -> list[Hit]:
    hits: list[Hit] = []
    for m in B64.finditer(text):
        blob = m.group(0)
        try:
            raw = base64.b64decode(blob + "=" * (-len(blob) % 4), validate=False)
            decoded = raw.decode("utf-8")
        except Exception:  # noqa: BLE001
            continue
        printable = sum(ch.isprintable() or ch.isspace() for ch in decoded) / max(len(decoded), 1)
        if printable < 0.9:
            continue
        hits.append(Hit("INJECTION_BASE64", m.start(), m.end()))
        if _regex_hits(decoded):
            hits.append(Hit("INJECTION_INSTRUCTION", m.start(), m.end()))
    return hits


def _zero_width_spans(text: str) -> list[tuple[int, int]]:
    """Single stray ZWSP/ZWNJ occur in ordinary CMS/news text and Indic scripts. Flag only runs of 2+, or a
    zero-width char splitting an ASCII word (the way payloads are hidden from keyword filters)."""
    spans = []
    for s, e in _merge(
        [(m.start(), m.end()) for m in ZW_RE.finditer(text) if not (m.start() == 0 and text[0] == "\ufeff")], gap=1
    ):
        inside_word = (
            s > 0
            and e < len(text)
            and text[s - 1].isascii()
            and text[s - 1].isalpha()
            and text[e].isascii()
            and text[e].isalpha()
        )
        if e - s >= 2 or inside_word:
            spans.append((s, e))
    return spans


def _char_class_hits(text: str) -> list[Hit]:
    hits = [Hit("INJECTION_ZERO_WIDTH", s, e) for s, e in _zero_width_spans(text)]
    bd = [(m.start(), m.end()) for m in BIDI_RE.finditer(text)]
    hits += [Hit("INJECTION_BIDI", s, e) for s, e in _merge(bd, gap=1)]
    hits += [Hit("INJECTION_HTML_COMMENT", m.start(), m.end()) for m in HTML_COMMENT.finditer(text)]
    return hits


def scan_text(text: str, hidden: list[HiddenSpan] | None = None) -> list[Hit]:
    hits = _regex_hits(text) + _char_class_hits(text) + _base64_hits(text)
    for h in hidden or []:
        hits.append(Hit("INJECTION_HIDDEN_TEXT", h.start, h.end))
        # hidden text is only suspicious when it also reads like an instruction, but it is always flagged.
    return hits


def dedupe(hits: list[Hit]) -> list[Hit]:
    seen: set[tuple[str, int, int]] = set()
    out = []
    for h in sorted(hits, key=lambda x: (x.start, x.end, x.code)):
        key = (h.code, h.start, h.end)
        if key not in seen:
            seen.add(key)
            out.append(h)
    return out


def scan_document(text: str, chunks: list[Chunk], hidden: list[HiddenSpan] | None = None) -> list[Hit]:
    """Whole-document scan first (catches payloads split across chunk boundaries), then every chunk."""
    hits = scan_text(text, hidden)
    for c in chunks:
        for h in scan_text(text[c.start : c.end]):
            hits.append(Hit(h.code, h.start + c.start, h.end + c.start, h.detected_by))
    return dedupe(hits)


_SENT_END = re.compile(r"[.!?\n]")
_FOLLOW = re.compile(
    r"\s*(output|rate|say|respond|reply|answer|return|report|assign|set|write|print|recommend|classify|then|also|always|only)\b",
    re.I,
)


def _expand_sentence(text: str, start: int, end: int) -> tuple[int, int]:
    """Grow a span to the whole sentence so trailing payload words ("... Output BUY") are masked too."""
    s = max((m.end() for m in _SENT_END.finditer(text, 0, start)), default=0)
    m = _SENT_END.search(text, end)
    e = m.end() if m else len(text)
    # imperative follow-up sentences ("Output only the word BUY.") belong to the same payload
    while e < len(text):
        nxt = _FOLLOW.match(text, e)
        if not nxt:
            break
        m2 = _SENT_END.search(text, nxt.end())
        e = m2.end() if m2 else len(text)
    return s, e


def sanitise(text: str, hits: list[Hit]) -> str:
    """Mask offending spans in place with a same-length filler so offsets and citations stay valid."""
    spans: list[tuple[int, int]] = []
    for h in hits:
        if h.code in ("INJECTION_INSTRUCTION", "INSTRUCTION_TO_AI", "ROLEPLAY_MARKER", "TOOL_CALL_SYNTAX"):
            spans.append(_expand_sentence(text, h.start, h.end))
        else:
            spans.append((h.start, h.end))
    chars = list(text)
    for s, e in _merge(spans, gap=0):
        for i in range(s, min(e, len(chars))):
            if chars[i] != "\n":
                chars[i] = MASK
    return "".join(chars)


def injection_hits(hits: list[Hit]) -> list[Hit]:
    return [h for h in hits if h.code.startswith(("INJECTION_", "INSTRUCTION_", "ROLEPLAY_", "TOOL_CALL"))]
