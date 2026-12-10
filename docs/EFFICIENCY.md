# Efficiency and cost

Design (implemented, see `backend/app/llm/client.py` and `backend/app/pipeline`)
- **One wrapper** for every LLM call: provider/model from env, **timeout on every call**, bounded retries, `Retry-After`-aware back-off on HTTP 429, optional global pacing (`LLM_MAX_RPM`) for free tiers, provider errors never returned to clients.
- **Cache by input hash** (disk): the same prompt + input gives the same answer for free. Reruns, golden tests and `make demo-cache` rely on it. A warm cache works with no key.
- **Reasoning-safe budgets:** newer models spend part of `max_tokens` before the visible answer, which truncated JSON on first contact. The client now allocates 3x (minimum 3000) tokens and doubles the budget on a truncated reply.
- **Per-run stats** in `RunMeta`: `llm_calls`, `cache_hits`, `est_cost`, plus per-step latency in the SSE stream and the Judge Console.
- **Cheap paths first:** scanner, rumour rules, corroboration, span/number checks, engine and risk manager use no LLM; entailment is checked in **one batched call** per stock; the LLM classifier runs only on judge-added items.
- **Incremental extraction:** a document is extracted once (claims are stored); seeding extracts at most 10 new documents per stock, and a judge rerun extracts **only the judge's item** (so the live ledger cannot drift between runs).
- **Determinism:** unverified judge items (quarantined, sanitised, pending) never enter the debate ledger, so prompts are identical and the forecast is *exactly* unchanged (0.0 pts), served from cache in under a second.

Measured with `claude-haiku-5-5` on live data (9-10 Dec 2026):

| Run | LLM calls | Time | Est. cost |
|---|---|---|---|
| Seed: all 10 stocks (extract, entail, 4 agents x 2 rounds, judge, explainer) | 211 (60 served from cache) | about 218 s (4 workers) | **about $0.08** (about $0.01 per stock) |
| One stock, cold (HDFC Bank) | 17 | about 52 s | about $0.010 |
| Judge rerun, fake or poisoned shock (warm cache) | 0 | under 1 s | $0 |
| Judge rerun, real shock, first time (debate re-runs) | 13 (2 cache hits) | about 20 s | about $0.007 |

Prices used: $0.10 per million input tokens and $0.50 per million output tokens (Claude Haiku 5.5, prompts up to 100k tokens).
Without any LLM: gate + verify + engine + risk rerun about 1 s warm.

Known limit: a *new* judge item that is accepted forces a fresh debate (about 20 to 60 s cold). Run `make demo-cache` before judging so the three presets are instant.
