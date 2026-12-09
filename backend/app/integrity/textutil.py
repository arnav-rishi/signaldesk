"""Text folding and near-duplicate helpers shared by the scanner, rumour and corroboration modules."""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

ZERO_WIDTH = "​‌‍⁠﻿­᠎͏"
BIDI = "‪‫‬‭‮⁦⁧⁨⁩؜‎‏"
HOMOGLYPHS = str.maketrans(
    {
        "а": "a",
        "е": "e",
        "о": "o",
        "р": "p",
        "с": "c",
        "х": "x",
        "і": "i",
        "ѕ": "s",
        "ԁ": "d",
        "ɡ": "g",
        "ո": "n",
        "ν": "v",
        "ο": "o",
        "α": "a",
        "ρ": "p",
        "ι": "i",
        "κ": "k",
    }
)
STOP = set(
    """a an the and or of to in on at for by with from as is are was were be been it its this that these those
has have had will would can could should may might not no but if then than so such into over after before about
says said say per via also more most new up down out amid rs inr crore lakh""".split()
)


@lru_cache(maxsize=8192)
def fold(text: str) -> tuple[str, list[int]]:
    """Lower-case, NFKC-normalise, drop zero-width/bidi chars, map homoglyphs, collapse whitespace.
    Returns (folded, index_map) where index_map[i] is the offset in the ORIGINAL text of folded[i]."""
    out: list[str] = []
    idx: list[int] = []
    prev_space = False
    for i, ch in enumerate(text):
        if ch in ZERO_WIDTH or ch in BIDI:
            continue
        norm = unicodedata.normalize("NFKC", ch).translate(HOMOGLYPHS).lower()
        for c in norm:
            if c.isspace():
                if prev_space:
                    continue
                c, prev_space = " ", True
            else:
                prev_space = False
            out.append(c)
            idx.append(i)
    return "".join(out), idx


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+(?:[.%][0-9]+)?", fold(text)[0])


@lru_cache(maxsize=8192)
def content_tokens(text: str) -> frozenset[str]:
    return frozenset(t for t in tokens(text) if t not in STOP and len(t) > 2)


@lru_cache(maxsize=8192)
def shingles(text: str, k: int = 3) -> frozenset[tuple[str, ...]]:
    toks = tokens(text)
    if len(toks) < k:
        return frozenset({tuple(toks)}) if toks else frozenset()
    return frozenset(tuple(toks[i : i + k]) for i in range(len(toks) - k + 1))


def jaccard(a: frozenset | set, b: frozenset | set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def near_duplicate(a: str, b: str, threshold: float = 0.6) -> bool:
    return jaccard(shingles(a), shingles(b)) >= threshold


def overlap_coef(a: frozenset[str] | set[str], b: frozenset[str] | set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))
