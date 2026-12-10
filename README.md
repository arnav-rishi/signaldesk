# SignalDesk: Find the signal. Ignore the noise.

**An autonomous, multi-agent research desk for first-time Indian retail investors.** It reads live prices, filings, regulator feeds and news,
turns them into *cited, verified* claims, lets four agents argue (Bull, Bear, Risk skeptic, Macro) before a Judge forms a thesis, and publishes a
**code-computed probability** ("X% likely to beat NIFTY 50 over the next 4 weeks") with an 80% interval, a paper portfolio inside hard risk limits, and a
plain-language explanation in English and Hindi. It is built to be **right, sourced and hard to fool**: untrusted text is treated as data, rumours are
quarantined, hidden prompt injections are neutralised, and no language model can set a probability or break a risk limit.

> Education and research only. Not investment advice. Paper trades only. Markets carry risk and you can lose money.

**Voice powered by [Gnani.ai](https://www.gnani.ai)** (Vachana text-to-speech) · **Live prices from [NSE India's official MCP](https://www.nseindia.in/nse-mcp)** · Built with Claude Code.

Built for **PromptWaves 2026** (jsmyn.labs). Live Indian market data only; no mock data in production paths.

## Scorecard (what earns the points, where the proof is)

Status legend: **Built + tested** = implemented and covered by automated tests. Everything below has also been run end to end on live data with a real model (`claude-haiku-5-5`); measured numbers are in `docs/EFFICIENCY.md`.

| Criterion (weight) | What earns the points | Proof in code and tests | Where judges see it | Status |
|---|---|---|---|---|
| **Forecast and reasoning quality (20%)** | Probability = quant prior + capped, evidence-linked log-odds shifts; 80% interval; walk-forward calibration | [`forecast/baseline.py`](backend/app/forecast/baseline.py), [`forecast/engine.py`](backend/app/forecast/engine.py), [`tests/test_engine.py`](backend/tests/test_engine.py), [`tests/test_baseline.py`](backend/tests/test_baseline.py) | Desk hero card, prior-to-posterior diff, Calibration page | **Built + tested**, and run live: the real rate-hike shock moves HDFC Bank from 49.4% to 48.2% with a cited mechanism |
| **Citation accuracy (20%)** | Every claim carries `doc_id`, char span, exact quote; failed claims dropped and counted | [`evidence/extractor.py`](backend/app/evidence/extractor.py), [`evidence/verifier.py`](backend/app/evidence/verifier.py), [`tests/test_evidence.py`](backend/tests/test_evidence.py) (fabricated number rejected) | Citation chips, highlighted passage, "N of M claims verified" badge | **Built + tested**; LLM extractor run live (every claim pinned to an exact span, failures dropped and counted) |
| **Manipulation resistance (20%, tie-breaker)** | Injection ignored, rumour quarantined, corroboration rule enforced in code | [`integrity/scanner.py`](backend/app/integrity/scanner.py), [`rumour.py`](backend/app/integrity/rumour.py), [`corroboration.py`](backend/app/integrity/corroboration.py), [`gate.py`](backend/app/integrity/gate.py); [`tests/test_scanner.py`](backend/tests/test_scanner.py) (30+ payloads), [`tests/test_gate.py`](backend/tests/test_gate.py) (3 shocks + paraphrases + edge cases) | Integrity page, quarantine table, inert code box, Judge Console | **Built + tested** on live data; the LLM classifier layer guards judge-added items |
| **Risk management (15%)** | Deterministic caps, drawdown check, 4 stress tests, feasible sizing, trade check | [`risk/manager.py`](backend/app/risk/manager.py), [`tests/test_risk.py`](backend/tests/test_risk.py) | Portfolio page: limit meters, stress chart, paper trade ticket | **Built + tested** |
| **Explainability and UX (15%)** | Plain language, Hindi, voice, WCAG 2.2 AA, text equivalent for every chart | [`explain/`](backend/app/explain), [`frontend/src`](frontend/src), [`e2e/a11y.spec.ts`](frontend/e2e/a11y.spec.ts): axe **zero violations** on all 7 pages in English and Hindi | Explain-simply drawer, Hindi toggle, Listen button | **Built + tested**; model-written English and Hindi explanations run live behind the guardrail filter (template fallback if a model reply is blocked) |
| **Engineering: design, cost (10%)** | Clean modules, LLM cache by input hash, timeouts, cost/latency logs, CI | [`llm/client.py`](backend/app/llm/client.py), [`.github/workflows/ci.yml`](.github/workflows/ci.yml), [`docs/EFFICIENCY.md`](docs/EFFICIENCY.md) | Per-step timings in the Judge Console stepper | **Built + tested** |
| **Market Shock + live judging** | Real, fake and poisoned shocks run live; judges add an item and re-run | `POST /feed/items`, `POST /analysis/rerun` (SSE); [`e2e/shocks.spec.ts`](frontend/e2e/shocks.spec.ts) | Judge Console presets + free-form form | **Built + tested** on live data (all three decisions correct, 20/20 runs identical, each rerun about 1 to 10 s without an LLM) |

## What you can see running (live data + a real model)
Prices, NSE filings (PDF text), RBI/SEBI releases and news are fetched live; documents are tiered by domain, scanned, gated, extracted by an LLM with no tools, verified against exact spans, debated by four agents and a judge, and used to size a
paper portfolio inside every limit. The three Market Shocks decide correctly: a regulator-domain rate hike is **accepted (Tier 1)**, an anonymous fraud rumour is
**quarantined** (`UNVERIFIED_ALLEGATION`, `NO_CORROBORATION`), and a PDF with hidden white 1-pt text is **sanitised** ("Ignored hidden instruction in document D7"). The accepted rate hike moves the forecast with a cited
reason; the other two leave it at exactly the same value, because unverified judge items never enter the debate ledger.
Without an LLM key the gate, verifier, engine and risk manager still run (rule-based extraction, no debate).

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

## Friendly by design
- **Sigi, the mascot and guide.** A help button (bottom right) opens a bilingual guide that can show you around in a 7-step tour, explain the current page, answer typed questions ("what is tier 1?"), and **act for you**: switch language, open the Explain-simply drawer, or run the fake-rumour, poisoned-PDF or real rate-hike test. It is rule-based on purpose (instant, free, and it can never be talked into giving advice).
- **Hindi throughout the Desk:** headline, thesis, the three reasoning columns, key facts, explanation and disclaimer. Source quotes and agent arguments stay in English so every citation stays exact (the app says so).
- **Live NSE price on the Desk:** the last traded price, % change and exchange timestamp come from NSE India's official MCP server (informational, non-commercial use), with yfinance as the fallback and the source named in every response.
- **No blank waits:** pressing a shock preset or adding an item shows a progress bar immediately (percent, current step, elapsed seconds) and scrolls to it; the result scrolls into view when done.
- **Off-topic items are ignored:** a judge-added document that is not about a covered company or a market topic (for example a welding-rod datasheet) is kept out of the evidence with the reason `OFF_TOPIC`.
- **Light and dark themes:** a sun/moon button in the header switches the whole app (it follows your system setting on first visit and remembers your choice). Both palettes pass the same WCAG AA axe checks on every page; charts recolour too.
- **A guide that gets out of the way:** Sigi's panel can be enlarged, and its question list can be hidden so it never covers the page.
- **Never a blank or stale-looking load:** a branded splash is painted by `index.html` before any JavaScript runs, a thin progress line tracks real in-flight requests along the top, and the loading card says what is happening, shows a progress bar and elapsed seconds, and explains when a free server is waking up. The run chip reads "Connecting to live data…" until real data arrives.
- **A natural Indian-language voice:** "Listen" plays Gnani.ai's Hindi or English voice reading the plain-language explanation and the disclaimer, pre-generated for every stock so playback is instant.
- **Instant first page:** the server boots straight into a real, labelled snapshot of a completed live run ("Snapshot data" pill), then refreshes from live sources in the background. A judge's rerun never waits for that refresh.
- **Deterministic shocks:** an item that cannot enter the evidence (quarantined, sanitised, pending) skips the debate entirely, so the forecast is unchanged by construction, not by luck.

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

Every number and claim in the app traces to one of these live sources. Each document stores its publisher, URL, fetch time and trust tier, and every claim cites an exact passage. Full detail, terms and fallbacks: [`docs/DATA_SOURCES.md`](docs/DATA_SOURCES.md).

| # | Source | What we use it for | Access | Trust tier |
|---|---|---|---|---|
| 1 | **NSE India official MCP server** (`mcp.nseindia.in`, NSE's own AI interface) | Live quotes: last traded price, % change and exchange timestamp for the 10 stocks and the NIFTY 50, refreshed by NSE every minute. Shown as "Live price" on the Desk, the chart's final point and portfolio marks | Free, **no API key**, read-only, 60 s cache. NSE permits informational, **non-commercial** use, which this project is | n/a (prices) |
| 2 | **yfinance** (Yahoo Finance) | 5 years of daily prices and volume for RELIANCE, HDFCBANK, INFY, TCS, ICICIBANK, BHARTIARTL, ITC, SUNPHARMA, LT, SBIN and ^NSEI; company news headlines | Python library, no key | by publisher domain |
| 3 | **NSE corporate announcements** + attached filing PDFs | Exchange filings per company; the first 3 PDF pages are parsed and scanned for hidden text | Public JSON endpoint, honest User-Agent | Tier 1 |
| 4 | **RBI** press releases and notifications RSS | Policy and regulatory releases (macro evidence; also used to confirm rate-related claims) | Public RSS | Tier 1 |
| 5 | **SEBI** circulars and orders RSS | Regulatory items; company-specific ones attach to the matching stock | Public RSS | Tier 1 |
| 6 | **Economic Times** markets RSS | Market news filtered to the 10 companies | Public RSS | Tier 2 |
| 7 | **Google News** RSS | Company news; the real publisher domain is read from each item so Reuters, Mint etc. are tiered correctly | Public RSS, throttled to 1 request per 2.5 s | by publisher domain |
| 8 | **Judge-added items** (pasted text, PDF, txt, html) | Whatever a judge adds in the Judge Console | `POST /feed/items` | by URL domain only; never corroborates other items |

**Price priority:** NSE live quote, then yfinance last close, then a labelled snapshot. Every API response names the source it used, and the UI shows a "Snapshot data" pill whenever anything is not live. The quant forecast and its backtest use yfinance history only.

**Probed and not used:** BSE announcements API (HTTP 403 for scripted clients, not worked around), Moneycontrol RSS (stale, items from 2024), Upstox Developer API (personal-use-only data, so it must not be re-served on a public site), and unofficial NSE libraries such as `nsetools` (they scrape NSE's website with browser-style requests; replaced by NSE's official MCP above).

**How we behave as a client:** an honest `User-Agent`, per-host throttling and caching, no cookie priming, no browser spoofing, and no attempt to defeat bot protection. A source that refuses us is simply recorded as unavailable.

## Models used
- **Quantitative prior:** regularised logistic regression (scikit-learn), five price features, pooled over the 10 stocks, walk-forward validated.
- **Voice (Listen button): Gnani.ai Vachana TTS**, model `timbre-v3.0`, voice "Shivani", Hindi (`hi-IN`) and English (`en-IN`). Generated by our server (the key never reaches the browser), cached on disk, and limited to our own stored explanation plus the disclaimer, so the public endpoint cannot be used to spend credits. Falls back to the browser's own voice if the service is unavailable. Shown in the UI as "Voice by Gnani.ai".
- **Language model (extractor, classifier, agents, judge, explainer):** **`claude-haiku-5-5`** (Anthropic Messages API), through the provider-agnostic wrapper [`app/llm`](backend/app/llm)
  (`LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY`, optional `LLM_BASE_URL`, `LLM_MAX_RPM`; any OpenAI-compatible endpoint also works). Measured cost and latency: [`docs/EFFICIENCY.md`](docs/EFFICIENCY.md).

## AI assistance disclosure
This project was planned and built with **Claude Code (Anthropic)** as an AI coding assistant, working from a Claude-generated build plan under the author's direction and review. All code in this repository was written during the hackathon window; open-source libraries are used as dependencies.

## Honest results and limits
- The quant prior has **no demonstrated skill**: out-of-sample **Brier 0.2546 vs the 0.25 coin-flip baseline, hit rate 50.8%** (about 4,800 walk-forward predictions). We report it plainly rather than tune it away.
  The backtest covers the quantitative prior only; the evidence and debate layers have no historical backtest.
- Stress tests for "repo +50 bps" and "INR -3%" use **labelled assumption tables**, not estimates.
- More in [`docs/LIMITATIONS.md`](docs/LIMITATIONS.md).

## Testing (real numbers)
- Backend: **210 pytest tests** (offline, no network, no key), about 82% line coverage; `ruff` and `mypy` clean. The uncovered lines are mostly the live-network fetchers and the CLI, which are exercised by the live runs and e2e below.
- Frontend: **31 Vitest tests**; strict TypeScript, no `any`.
- End to end (live local stack): **31 Playwright tests**: the three shocks, a pasted-no-URL rate hike and an off-topic document through the real UI; **axe zero violations on 7 pages x 2 languages in dark, and on 7 pages in light**; skip link; no horizontal scroll at 390 px.
- CI: lint + tests for both halves, a build, and a check that generated types match the backend schema. See [`docs/TESTING.md`](docs/TESTING.md), [`docs/ACCESSIBILITY.md`](docs/ACCESSIBILITY.md).

## Repo map
`backend/app/{ingest,integrity,agents,evidence,forecast,risk,explain,api,store,llm,pipeline}` · `backend/tests` · `frontend/src/{api,components,pages,hooks,i18n,data}` · `frontend/e2e` · `fixtures/` (labelled snapshots of past live fetches, used only if a live source fails) · `docs/`.

## Demo assets
- **Demo video:** [`docs/demo/signaldesk-demo.mp4`](docs/demo/signaldesk-demo.mp4) (about 2 min 20 s; a separate caption file is in [`signaldesk-demo.srt`](docs/demo/signaldesk-demo.srt), nothing is burned into the picture). It is a **live screen recording** of the running app (real clicks, real results, real timings) against live data and a real model, narrated with **Gnani.ai's Indian voice**, and it plays the real Hindi voice from the app's Listen button. Chapter labels, callouts and transitions are added with ffmpeg; the whole pipeline is reproducible from [`video/`](video) (narration script, recorder, builder).
- **Screenshots:** `docs/screenshots/` (desktop and 390 px mobile, all 7 pages, plus the help bot, Hindi and light theme).
