# Devfolio submission: SignalDesk (PromptWaves 2026)

Copy each block into the matching field on promptwaves.devfolio.co. Everything here is true of the deployed build.

---

## Project name
`SignalDesk`

## Tagline
`An AI research desk for first-time Indian investors that cannot be fooled. Find the signal. Ignore the noise.`

---

## Project media (required)
Upload in this order (first image is the cover):

| # | File | Shows |
|---|---|---|
| 0 | `docs/devfolio/00-cover.png` | Title card |
| 1 | `docs/devfolio/01-desk.png` | Forecast, live NSE price, verified claims, citations |
| 2 | `docs/devfolio/02-debate.png` | Bull, Bear, Risk and Macro agents plus the Judge |
| 3 | `docs/devfolio/03-evidence.png` | Claim linked to its exact highlighted source passage |
| 4 | `docs/devfolio/04-integrity.png` | Quarantine table and the inert box showing a hidden prompt injection |
| 5 | `docs/devfolio/05-portfolio.png` | Limit meters and stress tests |
| 6 | `docs/devfolio/06-judge-console.png` | Live 6-step run: a fake rumour quarantined, forecast unchanged |
| 7 | `docs/devfolio/07-hindi.png` | Hindi mode |
| 8 | `docs/devfolio/08-sigi-light-theme.png` | Sigi the guide and the light theme |
| video | `docs/demo/signaldesk-demo.mp4` | Narrated demo, about 2 min 20 s |

Project logo: `docs/devfolio/logo-512.png`

If Devfolio wants a video link instead of an upload, upload `signaldesk-demo.mp4` to YouTube as **Unlisted** and paste that link.

---

## Project links
| Label | URL |
|---|---|
| Live demo | https://signaldesk-blond.vercel.app |
| GitHub | https://github.com/arnav-rishi/signaldesk |
| API docs (live backend) | https://signaldesk-api-6n1l.onrender.com/docs |
| Demo video | (your YouTube or Drive link, if you uploaded it there) |

## Builders
Arnav Mishra (already added). Add any teammates here.

## Platforms
Tick **Web** only.

## Technologies (search for each in the box and add)
Python, TypeScript, JavaScript, React, Tailwind CSS, HTML, CSS, FastAPI, Vite, SQLite, scikit-learn, pandas, LangGraph, Playwright, Vercel, Render, Claude (Anthropic), Gnani.ai

(If a tag does not exist, skip it. The ones that matter are Python, React, TypeScript, Tailwind CSS and FastAPI.)

---

## The problem it solves
**Millions of first-time investors in India decide what to buy from tips, social-media hype and headlines, while institutions run full research desks.** AI "research" is no fix: it hallucinates numbers that exist in no filing, cites nothing, makes vague calls with no testable probability, and is easy to fool with planted rumours or hidden instructions.

**SignalDesk is an autonomous research desk that is right, sourced and hard to fool.** For ten large Indian stocks it:

- **Researches live data:** NSE live quotes (via NSE India's official MCP), filings and PDFs, RBI and SEBI releases, and news.
- **Cites everything:** every claim links to an exact passage in a source document, re-checked by a verifier. Claims that fail are dropped, never shown.
- **Debates:** Bull, Bear, Risk and Macro agents argue from verified evidence only, and a Judge decides what counts.
- **Forecasts with a probability** (for example "47% likely to beat the NIFTY 50 over 4 weeks", with an 80% interval). **Code computes it, not a language model**, and code caps every evidence shift.
- **Rejects manipulation:** rumours, hype, look-alike domains and hidden prompt injections are quarantined or sanitised by deterministic rules, and trust comes from the source's domain, never a form field. Judges can add their own item and re-run live: a real RBI rate hike moves the forecast with cited reasons, while a fake fraud rumour and a poisoned PDF leave it exactly unchanged.
- **Manages risk in code:** a paper portfolio inside hard limits (10% per position, 30% per sector, 5% cash, 12% drawdown) with stress tests. No real money.
- **Explains simply** in English and Hindi, with a natural Indian-language voice (**Gnani.ai**), a guide mascot (Sigi), light and dark themes, and accessibility checked on every page.

Education and research only: no buy or sell commands, no promised returns, paper trades only. **Honest about its limits:** the quant prior has no real out-of-sample skill (Brier 0.2546 vs the 0.25 coin-flip baseline), and we say so in the app and the README.

---

## Challenges I ran into
**1. Manipulation defences flagged real data.** The first scanner quarantined genuine news and filings (a zero-width character in a Reuters headline, "act as a" in an RBI regulation, white text in a real HDFC PDF). I pinned each real string in a regression test, narrowed the rules, and made the PDF check sample the rendered background colour, so white-on-dark letterheads pass but white-on-white text is caught.

**2. Users could fake their own confirmation.** An item with an RBI-looking URL could "corroborate" another pasted claim, and a one-time tier upgrade was saved permanently. Fixed: user-added items can never corroborate others, tiers always come from the domain, and a rate *cut* no longer confirms a *hike*.

**3. LLMs are not deterministic, but "the forecast must not move" must be exact.** After a fake or poisoned item, a fresh debate drifted the forecast by about 0.75 points on noise alone. The fix was structural: items that cannot enter the evidence skip the debate and keep the existing forecast unchanged.

**4. Models truncated their own JSON.** Reasoning models spend part of `max_tokens` before answering, so replies were cut mid-string and the Judge never ran. I raised the budget, double it on a truncated reply, and require non-empty fields so retries fix blank output.

**5. Free-tier limits.** A free Gemini key allowed 20 requests a day, and one analysis needs about 170. I added request pacing, batched verification, trimmed extraction and moved to a small cheap model: all ten stocks now cost about 8 cents.

**6. Free data sources push back** (BSE 403, NSE blocking scripts, rate-limited news). I used honest, throttled clients with no spoofing, and NSE's official MCP for live prices.

**7. A free host that sleeps and wipes its disk** left the first page empty for minutes. I now ship a real snapshot of a live run, so the page renders in about a second (labelled "Snapshot data") while a background refresh runs, plus a splash and progress bar. I also found and fixed a lock that made judge reruns wait for that refresh.

**8. Honest numbers.** The quant model has no real out-of-sample skill, so we report the Brier score openly. I also learned to write demo narration only after recording, because it once said "a quarter of a point" while the screen showed +1.3.

---

## Data sources (the README lists these too)
NSE India official MCP (live quotes), yfinance (price history, news), NSE corporate announcements and filing PDFs, RBI press releases and notifications RSS, SEBI RSS, Economic Times markets RSS, Google News RSS. Voice: Gnani.ai Vachana TTS. Models: scikit-learn logistic regression (quant prior) and Claude Haiku 5.5 (extractor, debate, judge, explainer). AI coding assistant: Claude Code (disclosed in the README).

## LinkedIn / social post (optional)
> Built SignalDesk for #PromptWaves: an AI research desk for first-time Indian investors that cites every claim, rejects rumours and hidden prompt injections, computes probabilities in code, and speaks Hindi with @Gnani.ai's natural Indian voice. Live demo: https://signaldesk-blond.vercel.app
