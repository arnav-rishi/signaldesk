# Data sources

SignalDesk only serves **live** data. Every source below was probed on 9 Dec 2026 and is kept only if it returned
data. If a live source fails at runtime the pipeline falls back to a labelled snapshot in `/fixtures` (written from a
previous successful live fetch, never hand-made); anything served that way carries `is_fallback=true` and the UI shows
a **Snapshot data** pill. Terms of each provider are followed; sources are cited in the UI (Evidence page, data-sources strip).

## In use (returned data when probed)

| Source | What we take | How | Tier of its items |
|---|---|---|---|
| **yfinance** (Yahoo Finance) | Daily prices and volume for RELIANCE.NS, HDFCBANK.NS, INFY.NS, TCS.NS, ICICIBANK.NS, BHARTIARTL.NS, ITC.NS, SUNPHARMA.NS, LT.NS, SBIN.NS and ^NSEI (NIFTY 50); company news headlines | `yfinance` library, no key | prices: n/a; news by publisher domain |
| **NSE India official MCP server** (live quotes) | Last traded price, % change and exchange timestamp for the 10 stocks and the NIFTY 50, refreshed by NSE every minute. Shown on the Desk ("Live price"), the price chart's final point and portfolio marks. | JSON-RPC over HTTPS to `mcp.nseindia.in/cmmkt/mcp` (tools `cm_get_equity_stocks`, `cm_get_index_quote`); no key; honest User-Agent; cached 60 s, at most one request per stock per minute. NSE's terms allow **informational, non-commercial use only**, which is what this project is. | n/a (prices) |
| **NSE India corporate announcements** | Exchange filings per company, plus the attached filing PDF (first 3 pages, parsed with pdfplumber, also scanned for hidden text) | `GET nseindia.com/api/corporate-announcements?symbol=...` with an honest User-Agent; the host redirects to `nseindia.in` | Tier 1 (domain allow-list) |
| **RBI press releases RSS** | Policy and press releases | `rbi.org.in/pressreleases_rss.xml` | Tier 1 |
| **RBI notifications RSS** | Circulars, directions, notifications | `rbi.org.in/notifications_rss.xml` | Tier 1 |
| **SEBI RSS** | Circulars and orders; company-specific items attached to the matching ticker | `sebi.gov.in/sebirss.xml` | Tier 1 |
| **Economic Times markets RSS** | Market news, filtered to our 10 companies by name | two `economictimes.indiatimes.com/.../rssfeeds/*.cms` feeds | Tier 2 |
| **Google News RSS** | Company news (publisher domain read from the item's `<source>` so tiering uses the real publisher, e.g. Reuters = Tier 2) | `news.google.com/rss/search`, throttled to one call every 2.5 s and cached 15 min because it returns HTTP 429 on bursts | by publisher domain |
| **Judge-added items** | Anything pasted or uploaded in the Judge Console | `POST /feed/items` | by URL domain only; `origin="user"`, never corroborates others |

Price priority: NSE MCP live quote, then yfinance last close, then a labelled snapshot. Every response says which one it used (`price_source`, and the "Snapshot data" pill).
History (the quant prior, the 1-month chart) always comes from yfinance daily bars.

## Probed and not used

| Source | Result |
|---|---|
| BSE announcements API (`api.bseindia.com`) | HTTP 403 Access Denied for scripted clients. Not worked around. |
| NSE home page / unauthenticated browser-style access | HTTP 403. We use only the plain JSON endpoint above with an honest client and do not prime cookies or spoof a browser. If NSE refuses us, filings are simply absent and RBI/SEBI cover the Tier 1 gap. |
| Moneycontrol business RSS | Returns, but the feed is stale (latest items dated April 2024), so it fails the "live" requirement. |
| Upstox Developer API | Needs a personal account and its data is **personal-use only**, so it must not be re-served on a public site. Not used. |
| `nsetools` / unofficial NSE libraries | They scrape NSE's website with browser-style requests and cookies, which conflicts with our no-spoofing rule and NSE's terms. Replaced by NSE's official MCP above. |
| NSE MCP / nsetools | Not needed; yfinance covers quotes. |

## Provenance in the product

- Every `SourceDocument` stores `publisher`, `url`, `published_at`, `fetched_at`, `content_hash`, `tier`, `is_fallback`.
- Every claim cites `doc_id` + character span + exact quote, checked against the stored text.
- The quant prior is trained on 5 years of the yfinance prices above (see `docs/LIMITATIONS.md` for what it can and cannot claim).
