from __future__ import annotations

import json

import pytest
from pydantic import BaseModel

from app.config import Settings
from app.llm.client import LLMClient, LLMUnavailable, current_stats, reset_stats


class Out(BaseModel):
    answer: str


def client(tmp_path, key: str = "k") -> LLMClient:  # type: ignore[no-untyped-def]
    return LLMClient(
        Settings(llm_api_key=key, llm_cache_dir=str(tmp_path / "cache"), llm_provider="anthropic", llm_model="m")
    )


def test_cache_hit_is_free_and_golden(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    c = client(tmp_path)
    calls = []

    def fake_post(self, system, user, max_tokens):  # type: ignore[no-untyped-def]
        calls.append(user)
        return '```json\n{"answer": "42"}\n```', 100, 20

    monkeypatch.setattr(LLMClient, "_post", fake_post)
    reset_stats()
    a = c.complete_json("t", "sys", "user", Out)
    b = c.complete_json("t", "sys", "user", Out)
    assert a == b == Out(answer="42") and len(calls) == 1
    st = current_stats()
    assert st.calls == 2 and st.cache_hits == 1 and st.cost > 0 and st.steps[0]["step"] == "t"
    c.complete_json("t", "sys", "different user", Out)
    assert len(calls) == 2  # different input hash -> new call


def test_cached_answer_survives_without_a_key(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(LLMClient, "_post", lambda self, s, u, m: ('{"answer": "x"}', 1, 1))
    client(tmp_path).complete_json("t", "s", "u", Out)
    assert client(tmp_path, key="").complete_json("t", "s", "u", Out) == Out(answer="x")  # warm cache works offline


def test_no_key_and_no_cache_raises_unavailable(tmp_path) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(LLMUnavailable):
        client(tmp_path, key="").complete_json("t", "s", "u", Out)


def test_invalid_output_retries_then_fails_closed(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    outs = iter(["not json at all", '{"wrong": 1}', "still not json"])
    monkeypatch.setattr(LLMClient, "_post", lambda self, s, u, m: (next(outs), 1, 1))
    with pytest.raises(LLMUnavailable):
        client(tmp_path).complete_json("t", "s", "u", Out)


def test_invalid_then_valid_is_accepted(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    outs = iter(["oops", json.dumps({"answer": "ok"})])
    monkeypatch.setattr(LLMClient, "_post", lambda self, s, u, m: (next(outs), 1, 1))
    assert client(tmp_path).complete_json("t", "s", "u", Out).answer == "ok"


def test_provider_errors_are_masked(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    class R:
        status_code, text = 401, "invalid x-api-key sk-secret-123"

    monkeypatch.setattr("httpx.post", lambda *a, **k: R())
    with pytest.raises(LLMUnavailable) as e:
        client(tmp_path)._post("s", "u", 10)
    assert "sk-secret" not in str(e.value)


def test_truncated_reply_is_retried_with_a_bigger_budget(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Reasoning models can spend max_tokens before the visible answer; a cut-off JSON must be retried with more room."""
    budgets: list[int] = []
    outs = iter(['{"answer": "cut off mid', '{"answer": "whole"}'])

    def fake_post(self, system, user, max_tokens):  # type: ignore[no-untyped-def]
        budgets.append(max_tokens)
        return next(outs), 1, 1

    monkeypatch.setattr(LLMClient, "_post", fake_post)
    assert client(tmp_path).complete_json("t", "s", "u", Out, 500).answer == "whole"
    assert budgets[0] >= 3000 and budgets[1] == budgets[0] * 2
