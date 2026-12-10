# Testing

| Layer | Tool | Where | Network | What it proves |
|---|---|---|---|---|
| Backend unit + contract | pytest | `backend/tests` | none (temp SQLite, synthetic price series, fake LLM clients) | scanner (30+ injection payloads), gate decisions for the 3 shocks and paraphrases, corroboration edge cases, extractor/verifier (fabricated number rejected), forecast clamping, every risk cap and the stress arithmetic, API contracts, SSE order, security middleware, LLM cache/golden |
| Backend lint/types | ruff, mypy | `app`, `tests` | none | clean |
| Frontend unit | Vitest + Testing Library | `frontend/src/test` | none | status is never colour alone, inert code box, keyboard tabs, SSE parser, i18n key parity |
| Types sync | openapi-typescript | CI job `types-in-sync` | none | `src/types.ts` equals what the backend generates |
| End-to-end | Playwright | `frontend/e2e` | **live local stack** | the three Market Shocks + pasted-no-URL through the real UI; axe on every page x 2 languages; skip link; 390 px overflow |

Counts at the time of writing: **199** backend, **31** frontend, **31** end-to-end (26 accessibility/responsive/theme/loading/voice + 5 shocks).

Run: `make test`, `make lint`, `make e2e` (needs `make dev-api` and `make dev-web`).

Notes
- The e2e suite is intentionally not in CI because it needs live market data and the NSE/RBI feeds.
- Offline tests never use mock *product data*: synthetic series exist only inside tests as test doubles.
- Real-world regression tests: strings that once caused false positives on live data (zero-width characters in ET/Reuters headlines, "act as a" in an RBI regulation,
  "will reach 61.62km" in an L&T story) are pinned in `tests/test_scanner.py`.
