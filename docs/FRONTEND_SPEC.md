# Frontend spec (condensed from the build plan)

Dark, stark, premium React app. Seven pages, all fed by the API (`src/api/source.ts`). Tagline: "Find the signal. Ignore the noise."
Desktop-first at 1440 px, fully responsive to 390 px.

**Design tokens:** bg #050505, surface #0D0D0D, raised #141414, border rgba(255,255,255,0.08), text #F5F5F5, muted #9A9A9A, up/verified #34D399,
down #F87171, caution #FBBF24, info #60A5FA. Outfit (headings), Inter (body), JetBrains Mono (numbers, tickers, citation chips). Cards 16 px radius,
pills fully rounded, 8 px grid. Section label: 11 px uppercase wide tracking after a numbered pill. Soft radial glow behind the hero.

**Shell:** left icon rail (bottom tab bar on mobile) for Desk, Debate, Evidence, Integrity, Portfolio, Judge Console, Calibration. Top bar: logo, company
switcher (10 tickers, HDFCBANK default), "Paper trading only" badge, run status chip (run id, age, data-as-of IST), "Snapshot data" pill when `is_fallback` or
`cached_mode`, Beginner/Analyst and English/Hindi toggles. Footer on every page: the backend disclaimer (static copy as backup).

**Pages:** Desk (hero forecast, gauge, 80% interval band, verification badge with dropped-claim tooltip, 3-sentence thesis with citation chips, three
reasoning columns, 1M price vs NIFTY rebased to 100 with event markers, key facts with source chips, Explain-simply drawer with glossary and Listen);
Debate (four agent columns, round selector, Judge card, disagreement meter); Evidence (document library with tiers, claim-to-passage viewer with highlighted
span, verified-claims table with filters, data-sources strip); Integrity (stat row, quarantine table, inert code box, tier legend, corroboration rule);
Portfolio (positions + cash, limit meters, stress chart, paper trade ticket with risk check); Judge Console (three presets, free-form "add to feed" form,
6-step live stepper with timings, before/after diff card, run history); Calibration (reliability diagram, Brier vs 0.25, hit rate, 20 past forecasts,
explainer, "prior only" statement).

**Copy:** plain language, "the desk leans", "paper position", never buy/sell commands, never promised returns; jargon has tooltips.
**Numbers are never hardcoded in JSX.** The spec's example figures (58%, 52%, "14 of 14") are targets; the UI shows whatever the pipeline produced.
