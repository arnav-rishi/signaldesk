"""The only place that talks to an LLM provider.

* provider/model/key from env (Anthropic Messages API or any OpenAI-compatible endpoint)
* cache by input hash (disk), so reruns and golden tests are deterministic and cheap
* timeout on every call, bounded retries, no raw provider errors leaked upward
* per-run stats: calls, cache hits, tokens, latency per step, estimated cost
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.config import Settings, get_settings

log = logging.getLogger(__name__)
M = TypeVar("M", bound=BaseModel)


class LLMUnavailable(RuntimeError):
    """No key configured, quota exhausted, timeout, or unusable output. Callers degrade gracefully."""


@dataclass
class Stats:
    calls: int = 0
    cache_hits: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    cost: float = 0.0
    steps: list[dict] = field(default_factory=list)
    lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def add(self, step: str, ms: int, hit: bool, tin: int, tout: int, cost: float) -> None:
        with self.lock:
            self.calls += 1
            self.cache_hits += int(hit)
            self.tokens_in += tin
            self.tokens_out += tout
            self.cost += cost
            self.steps.append({"step": step, "ms": ms, "cache_hit": hit, "tokens_in": tin, "tokens_out": tout})


_stats = Stats()


def reset_stats() -> Stats:
    global _stats
    _stats = Stats()
    return _stats


def current_stats() -> Stats:
    return _stats


def _extract_json(text: str) -> str:
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fence:
        text = fence.group(1).strip()
    start = min((i for i in (text.find("{"), text.find("[")) if i >= 0), default=-1)
    if start < 0:
        raise ValueError("no JSON in model output")
    end = max(text.rfind("}"), text.rfind("]"))
    return text[start : end + 1]


class LLMClient:
    def __init__(self, settings: Settings | None = None) -> None:
        self.s = settings or get_settings()
        self.cache_dir = Path(self.s.llm_cache_dir)

    @property
    def available(self) -> bool:
        return bool(self.s.llm_api_key)

    # ------------------------------------------------------------ cache
    def _key(self, step: str, system: str, user: str, schema: str) -> str:
        raw = json.dumps([self.s.llm_provider, self.s.llm_model, step, system, user, schema], ensure_ascii=False)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def _cache_get(self, key: str) -> dict | None:
        p = self.cache_dir / f"{key}.json"
        if p.exists():
            try:
                return json.loads(p.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                return None
        return None

    def _cache_put(self, key: str, value: dict) -> None:
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        (self.cache_dir / f"{key}.json").write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")

    # ------------------------------------------------------------ providers
    def _post(self, system: str, user: str, max_tokens: int) -> tuple[str, int, int]:
        s = self.s
        if s.llm_provider == "anthropic":
            url = (s.llm_base_url or "https://api.anthropic.com").rstrip("/") + "/v1/messages"
            headers = {
                "x-api-key": s.llm_api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            }
            body: dict = {
                "model": s.llm_model,
                "max_tokens": max_tokens,
                "system": system,
                "messages": [{"role": "user", "content": user}],
                "temperature": 0,
            }
        else:
            base = (s.llm_base_url or "https://api.openai.com/v1").rstrip("/")
            url = base + "/chat/completions"
            headers = {"authorization": f"Bearer {s.llm_api_key}", "content-type": "application/json"}
            body = {
                "model": s.llm_model,
                "max_tokens": max_tokens,
                "temperature": 0,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "response_format": {"type": "json_object"},
            }
        last = "unknown"
        for attempt in range(3):
            try:
                r = httpx.post(url, headers=headers, json=body, timeout=s.llm_timeout_s)
            except httpx.HTTPError as exc:
                last = type(exc).__name__
                time.sleep(0.8 * (attempt + 1))
                continue
            if r.status_code == 400 and "temperature" in r.text and "temperature" in body:
                body.pop("temperature")
                continue
            if r.status_code in (429, 500, 502, 503, 529):
                last = f"http {r.status_code}"
                time.sleep(1.5 * (attempt + 1))
                continue
            if r.status_code >= 400:
                log.error("llm http %s: %s", r.status_code, r.text[:300])  # logged server-side only
                raise LLMUnavailable(f"provider returned http {r.status_code}")
            data = r.json()
            if s.llm_provider == "anthropic":
                text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
                u = data.get("usage", {})
                return text, int(u.get("input_tokens", 0)), int(u.get("output_tokens", 0))
            text = data["choices"][0]["message"]["content"] or ""
            u = data.get("usage", {})
            return text, int(u.get("prompt_tokens", 0)), int(u.get("completion_tokens", 0))
        raise LLMUnavailable(f"provider unreachable ({last})")

    # ------------------------------------------------------------ public API
    def complete_json(self, step: str, system: str, user: str, schema: type[M], max_tokens: int = 1500) -> M:
        key = self._key(step, system, user, schema.__name__)
        t0 = time.perf_counter()
        cached = self._cache_get(key)
        if cached is not None:
            try:
                out = schema.model_validate(cached)
                _stats.add(step, int((time.perf_counter() - t0) * 1000), True, 0, 0, 0.0)
                return out
            except ValidationError:
                pass
        if not self.available:
            raise LLMUnavailable("no LLM_API_KEY configured")
        tin = tout = 0
        err = ""
        for _attempt in range(2):
            prompt = (
                user if not err else f"{user}\n\nYour previous reply was invalid ({err}). Reply with valid JSON only."
            )
            text, a, b = self._post(system, prompt, max_tokens)
            tin, tout = tin + a, tout + b
            try:
                out = schema.model_validate(json.loads(_extract_json(text)))
                break
            except (ValueError, ValidationError) as exc:
                err = str(exc)[:200]
        else:
            raise LLMUnavailable("model output failed schema validation")
        self._cache_put(key, out.model_dump(mode="json"))
        cost = tin / 1e6 * self.s.llm_price_in_per_m + tout / 1e6 * self.s.llm_price_out_per_m
        _stats.add(step, int((time.perf_counter() - t0) * 1000), False, tin, tout, cost)
        log.info("llm step=%s ms=%d tin=%d tout=%d", step, int((time.perf_counter() - t0) * 1000), tin, tout)
        return out


_client: LLMClient | None = None


def get_llm() -> LLMClient:
    global _client
    if _client is None:
        _client = LLMClient()
    return _client


def set_llm(client: LLMClient | None) -> None:
    """Tests inject a fake client here."""
    global _client
    _client = client
