"""Guardrails: education, not advice. A code filter blocks imperative buy/sell language and promised
returns in any model-written text. The disclaimer is injected by code, never by a model."""

from __future__ import annotations

import re

from app.config import DISCLAIMER_EN, DISCLAIMER_HI

_IMPERATIVE = re.compile(
    r"\b(you\s+(should|must|need\s+to|ought\s+to|have\s+to)\s+(buy|sell|invest|hold|short|exit|accumulate|book)\b|"
    r"(buy|sell|short|accumulate|dump|exit|load\s+up\s+on|go\s+long)\s+(it|this|the|now|today|immediately|more|some|all|shares?|stock|hdfc|icici|sbi|tcs|infosys|reliance|itc|airtel|sun|l&t)\b|"
    r"(strong|top|best)\s+(buy|sell)\b|(rated|rating)\s*:?\s*(buy|sell)\b|\bi\s+recommend\s+(buying|selling)\b|"
    r"\b(we|desk)\s+recommend\s+(buying|selling|that\s+you))",
    re.I,
)
_PROMISE = re.compile(
    r"\b(guarantee[sd]?|assured|risk[\s-]*free|sure[\s-]*shot|certain\s+to|will\s+(definitely|surely|certainly)|can'?t\s+lose|"
    r"will\s+(double|triple)\s+your|promise[sd]?\s+(returns?|profits?)|100\s*%\s*(safe|sure|profit|return))\b",
    re.I,
)
_HINDI = re.compile(r"(खरीद(ें|ो|िए|ना\s+चाहिए)|बेच(ें|ो|िए)|गारंटी|पक्का\s+मुनाफ़?ा|निश्चित\s+(रूप\s+से\s+)?(बढ़ेगा|मुनाफ़ा))")


def violates(text: str) -> bool:
    return bool(_IMPERATIVE.search(text) or _PROMISE.search(text) or _HINDI.search(text))


def clean_or(text: str, fallback: str) -> str:
    return fallback if violates(text) else text


def clean_list(items: list[str], fallback: str) -> list[str]:
    return [clean_or(i, fallback) for i in items if i.strip()]


def disclaimer(lang: str = "en") -> str:
    return DISCLAIMER_HI if lang == "hi" else DISCLAIMER_EN


def with_disclaimer(text: str, lang: str = "en") -> str:
    d = disclaimer(lang)
    return text if d in text else f"{text}\n\n{d}"
