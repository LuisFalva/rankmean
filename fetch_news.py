# -*- coding: utf-8 -*-
"""
Collects recent news about the companies on the current list, from a closed
allowlist of established financial newsrooms, and writes news/news.json.

    python fetch_news.py

- Source: the Google News RSS search, restricted to the allowlisted sites. Every
  item is checked again against the allowlist using the publisher domain that the
  feed reports, so nothing outside the list can slip in.
- Only metadata is stored: headline, outlet, date, link and the ticker it refers
  to. No article text is copied.
- ETFs and commodity funds are skipped: news about a fund is rarely about the fund.
"""

import datetime as dt
import email.utils
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

import pandas as pd

OUT = os.path.join("news", "news.json")
PICKS = os.path.join("track", "picks.csv")
PER_TICKER = 4
MAX_ITEMS = 40
WINDOWS = ["30d", "90d"]  # widen the window when a company has little recent coverage

# Publisher domain -> name shown on the site.
OUTLETS = {
    "reuters.com": "Reuters",
    "bloomberg.com": "Bloomberg",
    "ft.com": "Financial Times",
    "wsj.com": "The Wall Street Journal",
    "apnews.com": "Associated Press",
    "economist.com": "The Economist",
    "barrons.com": "Barron's",
    "asia.nikkei.com": "Nikkei Asia",
    "cnbc.com": "CNBC",
}

# Search terms per ticker: the company name as newsrooms write it. A headline is kept only
# if it names the company (the term itself or one of its ALIASES).
QUERIES = {
    "HDB": "HDFC Bank", "NTES": "NetEase", "BAP": "Credicorp", "NVO": "Novo Nordisk", "ACN": "Accenture",
    "MELI": "MercadoLibre", "TSM": "TSMC", "ASML": "ASML", "ABEV": "Ambev", "BAX": "Baxter International",
    "ITUB": "Itau Unibanco", "BRFS": "BRF SA", "CHKP": "Check Point Software", "AZN": "AstraZeneca",
    "BBD": "Bradesco", "UL": "Unilever", "DEO": "Diageo", "RIO": "Rio Tinto", "LRLCY": "L'Oreal",
    "NVS": "Novartis", "SNY": "Sanofi", "GSK": "GSK", "RY": "Royal Bank of Canada", "TTM": "Tata Motors",
    "SAP": "SAP", "BIDU": "Baidu", "BRK-B": "Berkshire Hathaway", "CRH": "CRH plc", "VALE": "Vale",
    "TM": "Toyota", "SIEGY": "Siemens", "SONY": "Sony", "TTE": "TotalEnergies", "HMC": "Honda",
    "SAN": "Banco Santander", "TEVA": "Teva Pharmaceutical", "MUFG": "Mitsubishi UFJ",
}


ALIASES = {
    "TSM": ["TSMC", "Taiwan Semiconductor"], "NVO": ["Novo Nordisk", "Novo"], "CHKP": ["Check Point"],
    "HDB": ["HDFC"], "ITUB": ["Itau", "Itaú"], "BRK-B": ["Berkshire"], "TTM": ["Tata Motors", "Jaguar Land Rover"],
    "MUFG": ["MUFG", "Mitsubishi UFJ"], "BAX": ["Baxter"], "TEVA": ["Teva"], "LRLCY": ["L'Oreal", "L’Oréal", "L'Oréal"],
    "RY": ["Royal Bank of Canada", "RBC"], "SAN": ["Santander"], "BRFS": ["BRF"], "CRH": ["CRH"],
}
# Quote and data pages are not news.
NOT_NEWS = re.compile(r"stock price|in real time|stock quote|share price today|Financials \||\| [A-Z.-]{1,6}$", re.I)
# Company press releases syndicated on newsroom sites use these title-case verbs; reporting does not.
PRESS_RELEASE = re.compile(r"\b(Announces|Launches|Unveils|Introduces|Advances|Demonstrates|Showcases|Celebrates|[Dd]emonstrates|to Present at|Reports (First|Second|Third|Fourth)[- ]Quarter)\b")
MAX_AGE_DAYS = 90
PAUSE_S = 4
RETRY_WAITS = [30, 120]


def is_news(item, ticker, term):
    age = dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(item["published"])
    return (names_company(item["title"], ticker, term) and not NOT_NEWS.search(item["title"])
            and not PRESS_RELEASE.search(item["title"]) and age.days <= MAX_AGE_DAYS)


def names_company(title, ticker, term):
    words = ALIASES.get(ticker, [term])
    return any(re.search(r"(?<![\w])" + re.escape(w) + r"(?![\w])", title, re.I) for w in words)


def current_tickers():
    """Tickers of the latest published list; before the first list, the current ranking."""
    if os.path.exists(PICKS):
        log = pd.read_csv(PICKS)
        if len(log):
            return list(log[log["as_of"] == log["as_of"].max()].sort_values("rank")["symbol"])
    from capture_model import backtest, load_prices, top_picks
    from fetch_data import SYMBOLS
    return [SYMBOLS[c] for c in top_picks(backtest(load_prices(av=True))["rank_now"])]


def outlet_of(url):
    host = urllib.parse.urlparse(url).netloc.lower()
    for domain, name in OUTLETS.items():
        if host == domain or host.endswith("." + domain):
            return name
    return None


def search(term, window):
    sites = " OR ".join("site:" + d for d in OUTLETS)
    q = '"{}" ({}) when:{}'.format(term, sites, window)
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": q, "hl": "en-US", "gl": "US", "ceid": "US:en"})
    req = urllib.request.Request(url, headers={"User-Agent": "rankmean-news/1.0"})
    for wait in RETRY_WAITS + [None]:
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                root = ET.fromstring(r.read())
            break
        except urllib.error.HTTPError as e:
            if e.code != 429 or wait is None:
                raise
            time.sleep(wait)  # rate limited: wait and retry
    items = []
    for it in root.iter("item"):
        src = it.find("source")
        outlet = outlet_of(src.get("url", "")) if src is not None else None
        if not outlet:
            continue  # outside the allowlist, whatever the search returned
        title = (it.findtext("title") or "").strip()
        # Google appends " - Outlet" to the headline: drop it, the outlet is shown separately.
        title = re.sub(r"\s+-\s+[^-]+$", "", title)
        published = email.utils.parsedate_to_datetime(it.findtext("pubDate"))
        items.append({"title": title, "outlet": outlet, "url": it.findtext("link"),
                      "published": published.astimezone(dt.timezone.utc).isoformat()})
    return items


def main():
    try:
        collect()
    except (urllib.error.URLError, ET.ParseError) as e:
        # Keep the previous news/news.json rather than publishing an empty section.
        sys.exit("News search failed ({}); news/news.json left unchanged.".format(e))


def collect():
    tickers = current_tickers()
    news, skipped = [], []
    for t in tickers:
        term = QUERIES.get(t)
        if not term:
            skipped.append(t)
            continue
        found = []
        for window in WINDOWS:
            found = search(term, window)
            time.sleep(PAUSE_S)
            relevant = [i for i in found if is_news(i, t, term)]
            if len(relevant) >= PER_TICKER:
                break
        found = [i for i in found if is_news(i, t, term)]
        seen = set()
        for item in sorted(found, key=lambda i: i["published"], reverse=True):
            key = item["title"].lower()
            if key in seen:
                continue
            seen.add(key)
            news.append({**item, "ticker": t, "company": term})
            if len(seen) >= PER_TICKER:
                break
    # One headline can mention two companies on the list: keep it once.
    unique = {}
    for item in sorted(news, key=lambda i: i["published"], reverse=True):
        unique.setdefault(item["title"].lower(), item)
    items = list(unique.values())[:MAX_ITEMS]
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    payload = {
        "fetched_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "tickers": tickers,
        "skipped_funds": skipped,
        "outlets": sorted(set(OUTLETS.values())),
        "items": items,
    }
    json.dump(payload, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("wrote {}: {} headlines for {} tickers (skipped funds: {})".format(
        OUT, len(items), len(tickers) - len(skipped), ", ".join(skipped) or "none"))
    if not items:
        sys.exit(1)


if __name__ == "__main__":
    main()
