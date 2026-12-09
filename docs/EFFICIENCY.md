# Efficiency and cost

Design (implemented, see `backend/app/llm/client.py` and `backend/app/pipeline`)
- **One wrapper** for every LLM call: provider/model from env, **timeout on every call**, bounded retries on 429/5xx, provider errors never returned to clients.
- **Cache by input hash** (disk): the same prompt + input gives the same answer for free. Reruns, golden tests and `make demo-cache` rely on it. A warm cache works with no key.
- **Per-run stats** in `RunMeta`: `llm_calls`, `cache_hits`, `est_cost` (token counts x the prices in env), plus per-step latency in the SSE stream and the Judge Console.
- **Cheap paths first:** the deterministic scanner, rumour rules, corroboration, verifier number/span checks, engine and risk manager use no LLM; the LLM classifier runs only on Tier 3/4 and uploaded documents.
- **Extraction is incremental:** a document is extracted once (claims are stored); at most 14 new documents per run; scan results are memoised by content hash.
- A judge rerun re-uses the stored ledger, so only the *new* document needs extraction and the debate re-runs (9 agent calls at most: 4 opening, 4 rebuttal, 1 judge, in 3 sequential rounds).

Measured (this machine, live data, **no LLM key configured**, so zero LLM calls):
- Full gate + verify + engine + risk rerun with one new item: about 1.1 s warm, 5 s cold; each of the 3 presets finished in under 11 s in 20 consecutive runs, with identical outcomes.
- Full analysis of all 10 stocks from live sources: about 2 minutes (dominated by polite, throttled network fetches).

**Pending a live key:** LLM cache hit rate and per-run LLM cost. They will be recorded here from `RunMeta` after the first real run; until then no figure is claimed.
