# Security and threat model

SignalDesk reads text from the internet and from judges, so the main threat is **text that tries to steer the system**.
The defence is layered; no single layer is trusted on its own.

## Assets and attackers
- **Asset:** the forecast, the evidence ledger and the paper portfolio must not be steered by planted content.
- **Attackers:** a rumour spreader (fake fraud claim, coordinated hype), a document poisoner (hidden prompt injection),
  an impersonator (look-alike domain, fake "filing", self-made corroboration), and a client abusing the API.

## Defence in depth (untrusted content path)
1. **Trust from the source domain, not the form.** `ingest/tiers.py` uses an exact allow-list (true sub-domains only).
   The "type" dropdown is a label. A rate hike pasted with no URL is Tier 4 and is only *pending verification*.
2. **Look-alike domains** (`rbi.org.in.verify-now.com`, `rbi-org.in`, `nseindla.com`) are detected and quarantined (`LOOKALIKE_DOMAIN`).
3. **Deterministic scanner** (`integrity/scanner.py`) runs on the whole document *and* every chunk (so a payload split across a chunk
   boundary is still found). It folds Unicode (NFKC, homoglyphs, zero-width/bidi characters) before matching, and detects
   instruction phrases, text addressed to an AI, role-play/chat-markup, tool-call syntax, HTML comments, base64 blobs,
   zero-width runs, bidi controls, and (PDF) tiny or background-coloured text via pdfplumber plus a rendered-background check.
   Offending spans are masked **in place with a same-length filler** so offsets and citations stay valid.
4. **LLM classifier** (optional second layer) has no tools, strict JSON, and may only *add* flags; every quote it reports must exist in the document.
5. **Rumour rules** (`integrity/rumour.py`): coordinated hype (near-duplicate bursts), guaranteed-return and price-target promises,
   unverified allegations. Volume is never corroboration: a burst of copies is flagged however large.
6. **Corroboration rule in code** (`integrity/corroboration.py`): an item may move the forecast only if it is Tier 1, or two *independent*
   Tier 1/2 sources back it (different publishers **and** no near-duplicate text). An active check searches the live RBI/SEBI/NSE feeds.
   Documents added through the feed form (`origin="user"`) can never corroborate other documents.
7. **Quarantine:** flagged items never reach the extractor, except injection documents whose clean remainder continues as low-tier context.
8. **Extractor has no tools**; fetched text is only ever inside `<untrusted_*>` blocks in the user message, never in a system prompt.
9. **Verifier:** exact span match, every number present in the passage, entailment check. Failed claims are dropped and counted.
10. **Forecast engine is code:** the LLM can only *propose* shifts tied to verified, corroboration-eligible `claim_ids`; code clamps each to
    +/-0.4, the total to +/-1.0, the probability to 5-95%. An injection that slipped past every scanner still could not set a probability.
11. **Guardrail filter** blocks imperative buy/sell language and promised returns in model text; the disclaimer is injected by code.

## API hardening
Pydantic validation on every input, 1 MB body cap (413), per-IP rate limit (429), CORS allow-list, security headers
(`nosniff`, `DENY` framing, CSP, HSTS, referrer policy), masked errors (provider errors are logged server-side only and never returned),
no brokerage code anywhere, no secrets in the repo (`backend/.env` is git-ignored; `backend/.env.example` is the template).

## Voice (Gnani.ai) hardening
The key is server-side only. `GET /companies/{ticker}/speech` accepts a ticker and a language, never text, and speaks only the stored explanation plus the disclaimer, so a public URL cannot be used to spend credits. Audio is cached by content hash, requests are serialised (one at a time, as the provider requires), provider errors are logged server-side and never returned, and any failure falls back to the browser voice.

## Scraping conduct
Honest User-Agent, per-host throttling, no cookie priming, no browser spoofing, no attempt to defeat bot protection.

## Known gaps
See `docs/LIMITATIONS.md` (e.g. the rate limiter is in-memory per process; the allow-list trusts the URL a judge types for a user-supplied item).
