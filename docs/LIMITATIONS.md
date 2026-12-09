# Limitations (read these before trusting a number)

**The probabilities are weak. This is deliberate honesty, not a bug.**
- The quant prior predicts "stock beats NIFTY 50 over the next 20 trading days" from five price features. Walk-forward out-of-sample on
  ~4,800 predictions it scores **Brier 0.2546 against the 0.25 coin-flip baseline and a 50.8% hit rate**: i.e. it has no demonstrated skill.
  Relative returns over 20 days are close to a coin flip for large caps. We did not tune against the out-of-sample window to hide this.
  Overlapping 20-day labels also make the samples non-independent, so even these figures are optimistic about precision.
- The backtest covers **the quantitative prior only**. The evidence ledger and the agent debate that adjust it have no historical backtest.
- The 80% interval width is a documented heuristic (wider when the reliability curve deviates from the diagonal, and when agents disagree), not a fitted predictive interval.
- Stress-test sector sensitivities for "repo +50 bps" and "INR -3%" are **labelled assumptions**, not estimates. NIFTY -10% uses 1-year betas; the bank scenario's spill-over to other sectors is an assumption.

**Data**
- Free sources only. NSE/BSE may refuse scripted clients (BSE returns 403 and is not used). Google News is rate limited. News articles often give only a headline and summary, so some claims are thin.
- Only the first 3 pages of NSE filing PDFs are parsed. Dates from some feeds are naive UTC.
- "Live" means as fresh as the last fetch (15 min cache). Judge items are processed immediately.

**Integrity gate**
- Rules, not magic. A novel obfuscation could pass the deterministic scanner; the LLM classifier (when a key is configured) and, above all, the forecast clamp are the backstops.
- Tier comes from the URL a user types for a user-supplied item. We do not fetch that URL to confirm the page exists. User items cannot corroborate other items, but a lone user item with an allow-listed domain is accepted by design (the "real shock" preset needs this).
- White-text detection samples the rendered page background; an unusual design could be misjudged. Invisible text with no instruction in it is masked silently rather than treated as an attack.
- Corroboration "same event" matching is a token-overlap heuristic.

**Product**
- Paper trading only; no brokerage code. Prices are end-of-day closes, so P&L on a fresh portfolio starts at 0%.
- Single-process SQLite and an in-memory rate limiter: fine for a demo, not for horizontal scaling. One analysis runs at a time (a lock keeps LLM stats and DB writes simple).
- Hindi text is model-generated and has not been reviewed by a native speaker. Browser speech needs a hi-IN/en-IN voice installed.
- Not investment advice.
