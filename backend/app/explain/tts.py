"""Text-to-speech through Gnani.ai's Vachana API (https://docs.gnani.ai/api/TTS/tts-inference).

Safety design:
* the API key stays on the server; the browser never sees it
* we only ever speak OUR OWN stored explanation (plus the disclaimer) for a stock/language, never arbitrary text,
  so a public URL cannot be used to spend the credits
* audio is cached on disk by content hash, so each explanation is synthesised once
* any failure raises TTSUnavailable and the UI falls back to the browser voice
"""

from __future__ import annotations

import hashlib
import logging
import re
import threading
from pathlib import Path

import httpx

from app.config import DISCLAIMER_EN, DISCLAIMER_HI, get_settings

log = logging.getLogger(__name__)
URL = "https://api.vachana.ai/api/v1/tts/inference"
MAX_CHARS = 2048
LANG_CODE = {"en": "en-IN", "hi": "hi-IN"}
_one_at_a_time = threading.Lock()  # Gnani allows one active request at a time per key


class TTSUnavailable(RuntimeError):
    """No key, quota used up, timeout or a provider error. Callers fall back to the browser voice."""


def available() -> bool:
    return bool(get_settings().gnani_api_key)


def speech_text(explanation: str, lang: str) -> str:
    """What is spoken: the plain-language explanation plus the disclaimer, trimmed to the API limit at a sentence end."""
    text = f"{explanation.strip()} {DISCLAIMER_HI if lang == 'hi' else DISCLAIMER_EN}".strip()
    if len(text) <= MAX_CHARS:
        return text
    cut = text[:MAX_CHARS]
    end = max(cut.rfind(". "), cut.rfind("। "), cut.rfind("."), cut.rfind("।"))
    return cut[: end + 1] if end > MAX_CHARS * 0.5 else cut


def _key(text: str, lang: str) -> str:
    s = get_settings()
    return hashlib.sha256(f"{s.gnani_model}|{s.gnani_voice}|{LANG_CODE[lang]}|{text}".encode()).hexdigest()


def synthesize(text: str, lang: str) -> bytes:
    """MP3 bytes for `text` in `lang` ('en' or 'hi'). Cached."""
    if lang not in LANG_CODE:
        raise TTSUnavailable("unsupported language")
    s = get_settings()
    cache = Path(s.tts_cache_dir) / f"{_key(text, lang)}.mp3"
    if cache.exists():
        return cache.read_bytes()
    if not s.gnani_api_key:
        raise TTSUnavailable("no GNANI_API_KEY configured")
    body = {
        "text": re.sub(r"\s+", " ", text)[:MAX_CHARS],
        "model": s.gnani_model,
        "voice": s.gnani_voice,
        "language": LANG_CODE[lang],
        "audio_config": {"container": "mp3", "sample_rate": 24000, "bitrate": "64k"},
    }
    with _one_at_a_time:
        if cache.exists():  # another request finished the same text while we waited
            return cache.read_bytes()
        try:
            r = httpx.post(
                URL,
                json=body,
                headers={"X-API-Key-ID": s.gnani_api_key, "Content-Type": "application/json"},
                timeout=30,
            )
        except httpx.HTTPError as exc:
            raise TTSUnavailable(f"provider unreachable ({type(exc).__name__})") from exc
        if r.status_code != 200 or not r.content:
            log.warning("gnani tts http %s: %s", r.status_code, r.text[:200])  # logged server-side only, never returned
            raise TTSUnavailable(f"provider returned http {r.status_code}")
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_bytes(r.content)
    return r.content
