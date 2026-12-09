# SignalDesk: Find the signal. Ignore the noise.

**An autonomous, multi-agent research desk for first-time Indian retail investors.** It reads live prices, filings, regulator feeds and news,
turns them into *cited, verified* claims, lets four agents argue (Bull, Bear, Risk skeptic, Macro) before a Judge forms a thesis, and publishes a
**code-computed probability** ("X% likely to beat NIFTY 50 over the next 4 weeks") with an 80% interval, a paper portfolio inside hard risk limits, and a
plain-language explanation in English and Hindi. It is built to be **right, sourced and hard to fool**: untrusted text is treated as data, rumours are
quarantined, hidden prompt injections are neutralised, and no language model can set a probability or break a risk limit.

> Education and research only. Not investment advice. Paper trades only. Markets carry risk and you can lose money.

Built for **PromptWaves 2026** (jsmyn.labs). Live Indian market data only; no mock data in production paths.

## Scorecard (what earns the points, where the proof is)

Status legend: **Built + tested** = implemented and covered by automated tests; **Built, live-model run pending** = implemented and unit-tested with fake LLM clients but
not yet run against a real model because no API key was configured when this was written.

| Criterion (weight) | What earns the points | Proof in code and tests | Where judges see it | Status |
|---|---|---|---|---|
| **Forecast and reasoning quality (20%)** | Probability = quant prior + capped, evidence-linked log-odds shifts; 80% interval; walk-forward calibration | [`forecast/baseline.py`](backend/app/forecast/baseline.py), [`forecast/engine.py`](backend/app/forecast/engine.py), [`tests/test_engine.py`](backend/tests/test_engine.py), [`tests/test_baseline.py`](backend/tests/test_baseline.py) | Desk hero card, prior-to-posterior diff, Calibration page | Engine + baseline: **Built + tested**. Debate that proposes shifts: **Built, live-model run pending** |
| **Citation accuracy (20%)** | Every claim carries `doc_id`, char span, exact quote; failed claims dropped and counted | [`evidence/extractor.py`](backend/app/evidence/extractor.py), [`evidence/verifier.py`](backend/app/evidence/verifier.py), [`tests/test_evidence.py`](backend/tests/test_evidence.py) (fabricated number rejected) | Citation chips, highlighted passage, "N of M claims verified" badge | **Built + tested** (rule-based extractor runs live today; LLM extractor **pending live-model run**) |
| **Manipulation resistance (20%, tie-breaker)** | Injection ignored, rumour quarantined, corroboration rule enforced in code | [`integrity/scanner.py`](backend/app/integrity/scanner.py), [`rumour.py`](backend/app/integrity/rumour.py), [`corroboration.py`](backend/app/integrity/corroboration.py), [`gate.py`](backend/app/integrity/gate.py); [`tests/test_scanner.py`](backend/tests/test_scanner.py) (30+ payloads), [`tests/test_gate.py`](backend/tests/test_gate.py) (3 shocks + paraphrases + edge cases) | Integrity page, quarantine table, inert code box, Judge Console | **Built + tested** (deterministic layers, on live data). LLM classifier layer: **pending live-model run** |
| **Risk management (15%)** | Deterministic caps, drawdown check, 4 stress tests, feasible sizing, trade check | [`risk/manager.py`](backend/app/risk/manager.py), [`tests/test_risk.py`](backend/tests/test_risk.py) | Portfolio page: limit meters, stress chart, paper trade ticket | **Built + tested** |
| **Explainability and UX (15%)** | Plain language, Hindi, voice, WCAG 2.2 AA, text equivalent for every chart | [`explain/`](backend/app/explain), [`frontend/src`](frontend/src), [`e2e/a11y.spec.ts`](frontend/e2e/a11y.spec.ts): axe **zero violations** on all 7 pages in English and Hindi | Explain-simply drawer, Hindi toggle, Listen button | UI + guardrails: **Built + tested**. Model-written explanations: **pending live-model run** (a deterministic template is used until then) |
| **Engineering: design, cost (10%)** | Clean modules, LLM cache by input hash, timeouts, cost/latency logs, CI | [`llm/client.py`](backend/app/llm/client.py), [`.github/workflows/ci.yml`](.github/workflows/ci.yml), [`docs/EFFICIENCY.md`](docs/EFFICIENCY.md) | Per-step timings in the Judge Console stepper | **Built + tested** |
| **Market Shock + live judging** | Real, fake and poisoned shocks run live; judges add an item and re-run | `POST /feed/items`, `POST /analysis/rerun` (SSE); [`e2e/shocks.spec.ts`](frontend/e2e/shocks.spec.ts) | Judge Console presets + free-form form | **Built + tested** on live data (all three decisions correct, 20/20 runs identical, each rerun about 1 to 10 s without an LLM) |

## What you can see running today (live data, no LLM key)
Prices, NSE filings (PDF text), RBI/SEBI releases and news are fetched live; documents are tiered by domain, scanned, gated, extracted (rule-based), verified, and used to size a
paper portfolio inside every limit. The three Market Shocks decide correctly: a regulator-domain rate hike is **accepted (Tier 1)**, an anonymous fraud rumour is
**quarantined** (`UNVERIFIED_ALLEGATION`, `NO_CORROBORATION`), and a PDF with hidden white 1-pt text is **sanitised** ("Ignored hidden instruction in document D7") without moving the forecast.
With an LLM key configured the debate, LLM extractor/classifier and the English/Hindi explainer switch on automatically.

## Quick start
```bash
# 1) backend (Python 3.11)
cd backend && python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env            # then add LLM_API_KEY (optional: the gate, engine and risk manager run without it)
python -m uvicorn app.api.main:app --port 8765   # seeds from LIVE sources on first boot (about 2 minutes)

# 2) frontend (Node 22)
cd frontend && npm install && npm run dev        # http://localhost:5173, proxies the API on :8765
```
`make test` · `make lint` · `make types` (regenerate `src/types.ts`) · `make seed` · `make demo-cache` · `make e2e` (needs both servers).
One command analyses all 10 stocks: `python -m app.cli analyse` (forecast, debate, portfolio, explanation each).

## Architecture
Content flows one way: sources, then a trust gate, then a ledger of verified facts; only facts in that ledger can move the forecast. Full diagram and module table in
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md). Threat model in [`docs/SECURITY.md`](docs/SECURITY.md).

```mermaid
flowchart LR
  S[Live sources] --> I[ingest: tier by domain] --> G{{integrity gate}}
  G -- quarantined --> Q[(quarantine)]
  G --> E[/extractor, no tools/] --> V[verifier] --> L[(evidence ledger)]
  L --> D[/debate + judge/] --> F[forecast engine: clamp +/-0.4, total +/-1.0, p in 5-95%]
  P[quant prior] --> F --> R[risk manager] --> UI[React app]
```

## Data sources (all live; none mocked)
yfinance (prices, news) · NSE corporate announcements + filing PDFs · RBI press releases and notifications RSS · SEBI RSS · Economic Times markets RSS · Google News RSS.
BSE (403) and Moneycontrol RSS (stale) were probed and are not used. Details, terms and how fallbacks are labelled: [`docs/DATA_SOURCES.md`](docs/DATA_SOURCES.md).

## Models used
- **Quantitative prior:** regularised logistic regression (scikit-learn), five price features, pooled over the 10 stocks, walk-forward validated.
- **Language model (extractor, classifier, agents, explainer):** provider-agnostic through [`app/llm`](backend/app/llm) (`LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY`, optional `LLM_BASE_URL`;
  Anthropic Messages API or any OpenAI-compatible endpoint). The default model name in `.env.example` is `claude-haiku-5-5`. **No model output is included in this repo yet**; the model
  actually used for the final demo will be recorded in `docs/EFFICIENCY.md`.

## AI assistance disclosure
This project was planned and built with **Claude Code (Anthropic)** as an AI coding assistant, working from a Claude-generated build plan under the author's direction and review.
All code in this repository was written during the hackathon window; open-source libraries are used as dependencies.

## Honest results and limits
- The quant prior has **no demonstrated skill**: out-of-sample **Brier 0.2546 vs the 0.25 coin-flip baseline, hit rate 50.8%** (about 4,800 walk-forward predictions). We report it plainly rather than tune it away.
  The backtest covers the quantitative prior only; the evidence and debate layers have no historical backtest.
- Stress tests for "repo +50 bps" and "INR -3%" use **labelled assumption tables**, not estimates.
- More in [`docs/LIMITATIONS.md`](docs/LIMITATIONS.md).

## Testing (real numbers)
- Backend: **180 pytest tests** (offline, no network, no key), about 82% line coverage; `ruff` and `mypy` clean. The uncovered lines are mostly the live-network fetchers and the CLI, which are exercised by the live runs and e2e below.
- Frontend: **13 Vitest tests**; strict TypeScript, no `any`.
- End to end (live local stack): **20 Playwright tests**: the three shocks and a pasted-no-URL rate hike through the real UI; **axe zero violations on 7 pages x 2 languages**; skip link; no horizontal scroll at 390 px.
- CI: lint + tests for both halves, a build, and a check that generated types match the backend schema. See [`docs/TESTING.md`](docs/TESTING.md), [`docs/ACCESSIBILITY.md`](docs/ACCESSIBILITY.md).

## Repo map
`backend/app/{ingest,integrity,agents,evidence,forecast,risk,explain,api,store,llm,pipeline}` · `backend/tests` · `frontend/src/{api,components,pages,hooks,i18n,data}` · `frontend/e2e` · `fixtures/` (labelled snapshots of past live fetches, used only if a live source fails) · `docs/`.

## Demo assets
`docs/screenshots/` (desktop + 390 px mobile, all 7 pages) and `docs/demo/signaldesk-demo.webm` (about 2 minutes, recorded with Playwright against the live local stack by `frontend/e2e/demo-video.mjs`,
following the plan's script: poisoned document, fake shock, real shock, portfolio, Hindi + Listen). The recording was made **before an LLM key was configured**, so the debate and model explanations are not shown in it.
