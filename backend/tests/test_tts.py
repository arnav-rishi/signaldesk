from __future__ import annotations

import httpx
import pytest
from fastapi.testclient import TestClient  # noqa: F401  (client fixture lives in test_api)

from app.config import DISCLAIMER_EN, DISCLAIMER_HI, Settings
from app.explain import tts


class FakeResp:
    def __init__(self, status: int = 200, content: bytes = b"\xff\xf3FAKEMP3") -> None:
        self.status_code, self.content, self.text = status, content, "err sk-secret"


@pytest.fixture()
def cfg(tmp_path, monkeypatch):  # type: ignore[no-untyped-def]
    s = Settings(gnani_api_key="k-123", tts_cache_dir=str(tmp_path / "tts"))
    monkeypatch.setattr(tts, "get_settings", lambda: s)
    return s


def test_request_matches_the_documented_gnani_contract(cfg, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    seen: dict = {}

    def post(url, json=None, headers=None, timeout=None):  # type: ignore[no-untyped-def]
        seen.update(url=url, json=json, headers=headers)
        return FakeResp()

    monkeypatch.setattr(httpx, "post", post)
    assert tts.synthesize("नमस्ते", "hi") == b"\xff\xf3FAKEMP3"
    assert seen["url"] == "https://api.vachana.ai/api/v1/tts/inference"
    assert seen["headers"]["X-API-Key-ID"] == "k-123"
    b = seen["json"]
    assert (b["model"], b["voice"], b["language"]) == ("timbre-v3.0", "Shivani", "hi-IN")
    assert b["audio_config"]["container"] == "mp3" and len(b["text"]) <= 2048


def test_audio_is_cached_so_credits_are_spent_once(cfg, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    calls: list[int] = []
    monkeypatch.setattr(httpx, "post", lambda *a, **k: calls.append(1) or FakeResp())
    tts.synthesize("same text", "en")
    tts.synthesize("same text", "en")
    tts.synthesize("different text", "en")
    assert len(calls) == 2


@pytest.mark.parametrize("resp", [FakeResp(401), FakeResp(429), FakeResp(500), FakeResp(200, b"")])
def test_provider_failures_become_tts_unavailable_without_leaking_details(cfg, monkeypatch, resp) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(httpx, "post", lambda *a, **k: resp)
    with pytest.raises(tts.TTSUnavailable) as e:
        tts.synthesize("x", "en")
    assert "sk-secret" not in str(e.value)


def test_network_errors_and_missing_key_are_unavailable(cfg, monkeypatch, tmp_path) -> None:  # type: ignore[no-untyped-def]
    def boom(*a, **k):  # type: ignore[no-untyped-def]
        raise httpx.ConnectTimeout("slow")

    monkeypatch.setattr(httpx, "post", boom)
    with pytest.raises(tts.TTSUnavailable):
        tts.synthesize("y", "hi")
    monkeypatch.setattr(tts, "get_settings", lambda: Settings(gnani_api_key="", tts_cache_dir=str(tmp_path / "t2")))
    with pytest.raises(tts.TTSUnavailable):
        tts.synthesize("z", "hi")
    with pytest.raises(tts.TTSUnavailable):
        tts.synthesize("z", "fr")  # unsupported language


def test_spoken_text_always_carries_the_disclaimer_and_respects_the_limit() -> None:
    assert tts.speech_text("Short.", "en").endswith(DISCLAIMER_EN)
    assert tts.speech_text("छोटा।", "hi").endswith(DISCLAIMER_HI)
    long = tts.speech_text("A sentence. " * 400, "en")
    assert len(long) <= tts.MAX_CHARS and long.endswith(".")
