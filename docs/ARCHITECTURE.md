# Architecture

Content flows one way: **sources -> trust gate -> ledger of verified facts -> forecast**. Only facts in the ledger can move a number.

```mermaid
flowchart LR
  subgraph Sources[Live sources]
    YF[yfinance prices + news]:::s
    NSE[NSE filings + PDFs]:::s
    RBI[RBI + SEBI feeds]:::s
    ET[ET + Google News RSS]:::s
    J[Judge Console feed item]:::s
  end
  Sources --> ING[ingest: hash, tier by domain, chunk]
  ING --> GATE{{integrity gate: scanner, rumour, corroboration}}
  GATE -- quarantined --> Q[(quarantine table)]
  GATE -- sanitised / accepted / pending --> EXT[/Extractor LLM - no tools/]
  EXT --> VER[verifier: exact span, numbers, entailment]
  VER -- dropped --> D[(dropped count)]
  VER --> LED[(evidence ledger)]
  LED --> DEB[/LangGraph debate: Bull, Bear, Risk, Macro, then Judge/]
  Q0[quant prior: walk-forward logistic] --> ENG
  DEB -- proposed shifts --> ENG[forecast engine: clamp +/-0.4, total +/-1.0, p in 5-95%]
  ENG --> RISK[risk manager: caps, drawdown, stress tests]
  ENG --> EXPL[/Explainer EN + HI + guardrail/]
  RISK --> API[FastAPI + SSE]
  EXPL --> API
  API --> UI[React: 7 pages]
  classDef s fill:#0D0D0D,stroke:#555,color:#eee;
```
Parallelograms (`/ /`) are the three LLM steps. They can only *propose*; code checks every output before the next step uses it.

## Pipeline stages (SSE order)
`ingest -> scan -> verify -> debate -> update -> risk`, each reported with its own milliseconds (`app/pipeline/runner.py`).

## Backend modules
| Module | Responsibility | LLM |
|---|---|---|
| `ingest` | prices, news, filings, uploads; hashing, tiering, chunking | no |
| `integrity` | scanner, rumour rules, corroboration, gate, LLM classifier | classifier can only add flags |
| `evidence` | extractor (exact-span pinning) and verifier | yes, no tools |
| `agents` | LangGraph debate and judge | yes |
| `forecast` | quant baseline, posterior engine, calibration JSON | no |
| `risk` | sizing, caps, drawdown, stress tests, trade check | no |
| `explain` | summary EN/HI, glossary, guardrail, disclaimer | yes, with code filter |
| `api` | REST, SSE rerun, RunMeta envelope, security middleware | no |
| `store` | SQLAlchemy models and repository (SQLite, WAL) | no |
| `llm` | provider wrapper, input-hash cache, timeout, stats | wrapper |
| `pipeline` | orchestration, rerun, demo cache | no |

## Data contract
`backend/app/schemas.py` is the only source of truth; `frontend/src/types.ts` is generated from the OpenAPI schema (`make types`, checked in CI).
Every API response is wrapped as `{data, meta: RunMeta, disclaimer, disclaimer_hi}`.

## Live updates
`POST /analysis/rerun` streams server-sent events: `{"event":"step","step":"scan","status":"done","ms":412,"detail":"..."}` x6, then `{"event":"diff","payload":RunDiff}`.
