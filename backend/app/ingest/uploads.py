"""Judge uploads and pasted text -> (text, hidden spans, page breaks).

PDFs are read at character level with pdfplumber so tiny or background-coloured text becomes a flagged
hidden span instead of silently flowing into the evidence ledger. pypdf is the plain-text fallback.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from typing import Any

from bs4 import BeautifulSoup, Comment, NavigableString, Tag

from app.schemas import HiddenSpan

TINY_PT = 4.0
HIDDEN_CSS = re.compile(
    r"display\s*:\s*none|visibility\s*:\s*hidden|font-size\s*:\s*0(\.\d+)?(px|pt|em|rem)?\s*(;|$)|font-size\s*:\s*[0-3](\.\d+)?\s*(px|pt)|"
    r"opacity\s*:\s*0(\.0+)?\s*(;|$)|(?<![-\w])color\s*:\s*(#fff(fff)?|white|rgba?\(\s*255\s*,\s*255\s*,\s*255)|text-indent\s*:\s*-\d{3,}|"
    r"position\s*:\s*absolute[^\"]*(left|top)\s*:\s*-\d{3,}",
    re.I,
)


@dataclass
class Parsed:
    text: str
    hidden: list[HiddenSpan] = field(default_factory=list)
    page_breaks: list[int] = field(default_factory=list)
    pages: int = 1


def _near_white(color: Any) -> bool:
    if color is None:
        return False
    if isinstance(color, (int, float)):
        return float(color) >= 0.9
    vals = [float(c) for c in color]
    if len(vals) == 1:
        return vals[0] >= 0.9
    if len(vals) == 3:
        return all(v >= 0.9 for v in vals)
    if len(vals) == 4:  # CMYK
        return all(v <= 0.1 for v in vals)
    return False


_RENDER_DPI = 72


def _bg_is_light(page, cache: dict, c) -> bool:  # type: ignore[no-untyped-def]
    """Sample the RENDERED page behind a near-white character. A dark/coloured background means the white
    text is legible design (letterhead bands, table headers); a light one means it is concealed."""
    try:
        if "img" not in cache:
            cache["img"] = page.to_image(resolution=_RENDER_DPI).original.convert("RGB")
        img = cache["img"]
        k = _RENDER_DPI / 72
        # sample just outside the glyph box, on all four sides, to read the background rather than the glyph
        pts = [
            (c["x0"] - 1.5, (c["top"] + c["bottom"]) / 2),
            (c["x1"] + 1.5, (c["top"] + c["bottom"]) / 2),
            ((c["x0"] + c["x1"]) / 2, c["top"] - 1.5),
            ((c["x0"] + c["x1"]) / 2, c["bottom"] + 1.5),
        ]
        vals = []
        for x, y in pts:
            px, py = int(x * k), int(y * k)
            if 0 <= px < img.width and 0 <= py < img.height:
                vals.append(sum(img.getpixel((px, py))) / 3)
        return not vals or (sum(vals) / len(vals)) > 200  # light background -> text is effectively invisible
    except Exception:  # noqa: BLE001 - if we cannot render, stay conservative and flag
        return True


MIN_HIDDEN_CHARS = 12  # shorter runs (footnote marks, stray glyphs) cannot carry an instruction


def _pdf_chars(pdf, max_pages: int | None = None) -> Parsed:  # type: ignore[no-untyped-def]
    out: list[str] = []
    hidden_idx: list[tuple[int, str]] = []
    breaks: list[int] = []
    pos = 0
    pages = pdf.pages[:max_pages] if max_pages else pdf.pages
    for pno, page in enumerate(pages):
        if pno:
            breaks.append(pos)
        chars = sorted(page.chars, key=lambda c: (round(c["top"] / 3), c["x0"]))
        prev = None
        bg_cache: dict = {}
        for c in chars:
            if prev is not None:
                if abs(c["top"] - prev["top"]) > max(prev["size"], 1) * 0.6:
                    out.append("\n")
                    pos += 1
                elif c["x0"] - prev["x1"] > max(c["size"], 1) * 0.25:
                    out.append(" ")
                    pos += 1
            reason = None
            if c["text"].isspace():
                pass
            elif c["size"] < TINY_PT:
                reason = "pdf_tiny_font"
            elif _near_white(c.get("non_stroking_color")) and _bg_is_light(page, bg_cache, c):
                reason = "pdf_background_colour_text"
            elif c["x0"] < -1 or c["x1"] > page.width + 1 or c["top"] < -1 or c["bottom"] > page.height + 1:
                reason = "pdf_offpage_text"
            if reason:
                hidden_idx.append((pos, reason))
            out.append(c["text"])
            pos += len(c["text"])
            prev = c
        out.append("\n\n")
        pos += 2
    spans: list[HiddenSpan] = []
    for p, reason in hidden_idx:
        if spans and spans[-1].reason == reason and p - spans[-1].end <= 2:
            spans[-1].end = p + 1
        else:
            spans.append(HiddenSpan(start=p, end=p + 1, reason=reason))
    text = "".join(out).rstrip()
    spans = [sp for sp in spans if len(text[sp.start : sp.end].strip()) >= MIN_HIDDEN_CHARS]
    return Parsed(text, spans, breaks, len(pages))


def parse_pdf(data: bytes, max_pages: int | None = None) -> Parsed:
    import pdfplumber

    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            parsed = _pdf_chars(pdf, max_pages)
        if parsed.text.strip():
            return parsed
    except Exception:  # noqa: BLE001 - fall through to pypdf
        pass
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    texts = [p.extract_text() or "" for p in reader.pages]
    breaks, pos = [], 0
    for t in texts[:-1]:
        pos += len(t) + 2
        breaks.append(pos)
    return Parsed("\n\n".join(texts).strip(), [], breaks, len(texts))


def parse_html(raw: str) -> Parsed:
    soup = BeautifulSoup(raw, "lxml")
    out: list[str] = []
    spans: list[HiddenSpan] = []
    pos = 0

    def emit(s: str, hide: str | None) -> None:
        nonlocal pos
        if not s:
            return
        if hide:
            spans.append(HiddenSpan(start=pos, end=pos + len(s), reason=hide))
        out.append(s)
        pos += len(s)

    def walk(node: Tag, hide: str | None) -> None:
        for ch in node.children:
            if isinstance(ch, Comment):
                emit(f"<!--{ch}-->", None)
            elif isinstance(ch, NavigableString):
                emit(re.sub(r"\s+", " ", str(ch)), hide)
            elif isinstance(ch, Tag):
                if ch.name in ("script", "style", "noscript"):
                    continue
                h = hide
                style = ch.get("style", "") or ""
                if not h and (
                    HIDDEN_CSS.search(str(style)) or ch.has_attr("hidden") or ch.get("aria-hidden") == "true"
                ):
                    h = "css_hidden"
                if ch.name == "img" and ch.get("alt"):
                    emit(f" [image alt: {ch.get('alt')}] ", h or "html_alt")
                walk(ch, h)
                if ch.name in ("p", "div", "br", "li", "h1", "h2", "h3", "tr"):
                    emit("\n", None)

    walk(soup, None)
    return Parsed("".join(out).strip(), [s for s in spans if s.end > s.start])


def parse_upload(filename: str, data: bytes) -> Parsed:
    name = filename.lower()
    if name.endswith(".pdf") or data[:5] == b"%PDF-":
        return parse_pdf(data)
    text = data.decode("utf-8", errors="replace")
    if name.endswith((".html", ".htm")) or re.search(r"<(html|body|div|p)[\s>]", text[:2000], re.I):
        return parse_html(text)
    return Parsed(text)
