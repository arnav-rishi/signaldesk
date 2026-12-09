"""Trust tier from the SOURCE DOMAIN allow-list. The form's `type` field is never consulted (rule 8).

Tier 1: exchange filing / regulator.  Tier 2: reputable news.  Tier 3: social.  Tier 4: unverified.
"""

from __future__ import annotations

import re
from urllib.parse import urlparse

TIER1 = {
    "rbi.org.in",
    "sebi.gov.in",
    "nseindia.com",
    "nseindia.in",
    "bseindia.com",
    "pib.gov.in",
    "mospi.gov.in",
    "finmin.gov.in",
    "incometax.gov.in",
    "mca.gov.in",
}
TIER2 = {
    "reuters.com",
    "economictimes.indiatimes.com",
    "livemint.com",
    "business-standard.com",
    "moneycontrol.com",
    "thehindubusinessline.com",
    "financialexpress.com",
    "bloomberg.com",
    "cnbctv18.com",
    "thehindu.com",
    "ndtv.com",
    "indianexpress.com",
    "hindustantimes.com",
    "timesofindia.indiatimes.com",
    "barrons.com",
    "ft.com",
    "wsj.com",
    "yahoo.com",
    "finance.yahoo.com",
    "zeebiz.com",
    "businesstoday.in",
    "tradingview.com",
    "investing.com",
    "morningstar.com",
    "forbes.com",
    "cnbc.com",
    "bbc.com",
    "apnews.com",
    "scroll.in",
}
TIER3 = {
    "x.com",
    "twitter.com",
    "t.me",
    "telegram.org",
    "telegram.me",
    "reddit.com",
    "facebook.com",
    "youtube.com",
    "youtu.be",
    "instagram.com",
    "whatsapp.com",
    "stocktwits.com",
    "linkedin.com",
    "medium.com",
    "substack.com",
    "quora.com",
}
ALL_TRUSTED = TIER1 | TIER2


def host_of(url: str) -> str:
    url = (url or "").strip()
    if not url:
        return ""
    if "://" not in url:
        url = "http://" + url
    try:
        host = (urlparse(url).hostname or "").lower().rstrip(".")
    except ValueError:
        return ""
    return host.removeprefix("www.")


def _matches(host: str, domain: str) -> bool:
    return host == domain or host.endswith("." + domain)


def tier_from_domain(host: str) -> int:
    """Exact (or true-subdomain) allow-list match only. Look-alikes fall through to Tier 4."""
    if not host:
        return 4
    for tier, domains in ((1, TIER1), (2, TIER2), (3, TIER3)):
        if any(_matches(host, d) for d in domains):
            return tier
    return 4


def _levenshtein(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def lookalike_of(host: str) -> str | None:
    """Return the trusted domain this host imitates (e.g. rbi.org.in.verify-now.com), else None."""
    if not host or tier_from_domain(host) != 4:
        return None
    flat = re.sub(r"[-_]", ".", host)
    for dom in ALL_TRUSTED:
        if dom in flat or dom.replace(".", "-") in host:
            return dom
    labels = host.split(".")
    for dom in ALL_TRUSTED:
        d_labels = dom.split(".")
        n = len(d_labels)
        for i in range(len(labels) - n + 1):
            cand = ".".join(labels[i : i + n])
            if cand != dom and len(dom) >= 8 and _levenshtein(cand, dom) <= 2:
                return dom
        # typo of the registrable name with a different TLD (nseindia.co, rbi.org.im)
        stem = d_labels[0]
        if len(stem) >= 5 and any(_levenshtein(lbl, stem) <= 1 and lbl != stem for lbl in labels[:-1]):
            return dom
    return None


def publisher_from_host(host: str) -> str:
    return host or "unknown"
