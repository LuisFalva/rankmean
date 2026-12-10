# -*- coding: utf-8 -*-
"""
Downloads monthly adjusted prices (dividends and splits) from Alpha Vantage for
the universe in data.xlsx and builds prices_av.csv (one column per series).

    export ALPHAVANTAGE_API_KEY=...   # or in the macOS Keychain: alphavantage-api-key
    python fetch_data.py                     # fetch whatever is missing
    python fetch_data.py --max-age-days 20   # also refetch anything older than 20 days

The free plan caps daily requests: each series is cached in cache/ and the
script can be rerun the next day; it only requests what is missing.
Alpha Vantage data is never committed to the repo (see .gitignore).
"""

import io
import os
import subprocess
import sys
import time
import urllib.parse
import urllib.request

import pandas as pd

# data.xlsx column -> Alpha Vantage symbol. The index and the futures are replaced by the
# equivalent ETF; non-U.S. listings were replaced by their ADR (see EXCLUDED below).
SYMBOLS = {
    "MXWDU Index": "ACWX",        # MSCI ACWI ex USA → iShares MSCI ACWI ex U.S. ETF
    "HDB US Equity": "HDB", "NTES US Equity": "NTES", "BAP US EQUITY": "BAP",
    "NVO US Equity": "NVO", "ACN US Equity": "ACN", "6861 JT Equity": "KYCCF",
    "MELI US Equity": "MELI", "AIR FP Equity": "EADSY", "TSM US Equity": "TSM",
    "ASML US Equity": "ASML", "ABEV US EQUITY": "ABEV", "BAX US EQUITY": "BAX",
    "KER FP Equity": "PPRUY", "MC FP Equity": "LVMUY", "ADS GR Equity": "ADDYY",
    "NESN SW Equity": "NSRGY", "UBI FP Equity": "UBSFY", "ITUB US Equity": "ITUB",
    "BRFS US Equity": "BRFS", "CHKP US EQUITY": "CHKP", "AZN US Equity": "AZN",
    "BBD US Equity": "BBD", "UL US Equity": "UL",
    "PA1 COMB Comdty": "PALL",    # palladium future -> ETF
    "GC1 Comdty": "GLD",          # gold future -> ETF
    "BAYN GR Equity": "BAYRY", "DEO US Equity": "DEO", "DG FP Equity": "VCISY",
    "RIO US Equity": "RIO", "LRLCY US Equity": "LRLCY", "NVS US Equity": "NVS",
    "SNY US Equity": "SNY", "GSK US Equity": "GSK", "RY US Equity": "RY",
    "TTM US Equity": "TTM", "IBE SM Equity": "IBDRY", "SAP US Equity": "SAP",
    "BIDU US EQUITY": "BIDU", "EWL US EQUITY": "EWL", "EEM US EQUITY": "EEM",
    "BRK/B US Equity": "BRK-B", "CRH US EQUITY": "CRH", "VALE US Equity": "VALE",
    "EWM US EQUITY": "EWM", "EWS US EQUITY": "EWS", "EWH US EQUITY": "EWH",
    "EWZ US EQUITY": "EWZ", "EWA US EQUITY": "EWA", "TM US Equity": "TM",
    "EWN US EQUITY": "EWN", "EWC US EQUITY": "EWC", "SLV US EQUITY": "SLV",
    "EWY US EQUITY": "EWY", "EWG US EQUITY": "EWG", "EWQ US EQUITY": "EWQ",
    "EZA US EQUITY": "EZA", "VGK US EQUITY": "VGK", "ECH US EQUITY": "ECH",
    "EWT US Equity": "EWT", "SIEGY US Equity": "SIEGY", "SNE US Equity": "SONY",
    "EWJ US EQUITY": "EWJ", "EWU US EQUITY": "EWU", "EWI US EQUITY": "EWI",
    "TOT US Equity": "TTE", "EWP US EQUITY": "EWP", "HMC US Equity": "HMC",
    "SAN US Equity": "SAN", "TEVA US Equity": "TEVA", "MUFG US Equity": "MUFG",
}
# Series that are not prices: the risk-free rate for Sharpe and Sortino.
EXTRA = {"TREASURY_3M": {"function": "TREASURY_YIELD", "interval": "monthly", "maturity": "3month"}}
# Left out of the universe: non-U.S. listings whose over-the-counter ADR does not reproduce
# the original series. validate_data.py found correlations of 0.51 to 0.93 against Bloomberg
# (U.S.-listed names score 1.00). Bayer, Vinci and Iberdrola are dropped for the same
# substitution, without data to validate them.
EXCLUDED = {
    "6861 JT Equity": "KYCCF", "AIR FP Equity": "EADSY", "KER FP Equity": "PPRUY", "MC FP Equity": "LVMUY",
    "ADS GR Equity": "ADDYY", "NESN SW Equity": "NSRGY", "UBI FP Equity": "UBSFY",
    "BAYN GR Equity": "BAYRY", "DG FP Equity": "VCISY", "IBE SM Equity": "IBDRY",
}
for _col in EXCLUDED:
    SYMBOLS.pop(_col, None)
CACHE = "cache"
OUT = "prices_av.csv"
PAUSE_S = 13  # the free plan also caps requests per minute


def api_key():
    key = os.environ.get("ALPHAVANTAGE_API_KEY")
    if key:
        return key
    try:
        return subprocess.check_output(
            ["security", "find-generic-password", "-s", "alphavantage-api-key", "-w"], text=True
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        sys.exit("ALPHAVANTAGE_API_KEY is not set")


def fetch(symbol, key):
    params = EXTRA.get(symbol, {"function": "TIME_SERIES_MONTHLY_ADJUSTED", "symbol": symbol})
    q = urllib.parse.urlencode({**params, "datatype": "csv", "apikey": key})
    with urllib.request.urlopen("https://www.alphavantage.co/query?" + q, timeout=60) as r:
        return r.read().decode("utf-8")


def is_stale(path, max_age_days):
    if not os.path.exists(path):
        return True
    if max_age_days is None or os.path.getsize(path) == 0:  # empty = Alpha Vantage has no data
        return False
    return time.time() - os.path.getmtime(path) > max_age_days * 86400


def main():
    os.makedirs(CACHE, exist_ok=True)
    max_age = int(sys.argv[sys.argv.index("--max-age-days") + 1]) if "--max-age-days" in sys.argv else None
    key = api_key()
    missing = []
    # Oldest first: if the daily limit runs out, tomorrow picks up where today stopped.
    pending = [(c, s) for c, s in list(SYMBOLS.items()) + [(k, k) for k in EXTRA] if is_stale(os.path.join(CACHE, s + ".csv"), max_age)]
    pending.sort(key=lambda cs: os.path.getmtime(os.path.join(CACHE, cs[1] + ".csv")) if os.path.exists(os.path.join(CACHE, cs[1] + ".csv")) else 0)
    for col, sym in pending:
        path = os.path.join(CACHE, sym + ".csv")
        body = fetch(sym, key)
        if body.startswith("timestamp"):
            open(path, "w").write(body)
            print("ok", sym)
        elif "Invalid API call" in body:
            open(path, "w").write("")  # the symbol does not exist on Alpha Vantage: do not retry
            print("no data", sym)
        else:  # request limit or another notice: stop and resume later
            print("Alpha Vantage replied:", body.replace(key, "***").strip()[:200])
            break
        time.sleep(PAUSE_S)

    missing += [k for k in EXTRA if is_stale(os.path.join(CACHE, k + ".csv"), max_age)]
    series = {}
    for col, sym in SYMBOLS.items():
        path = os.path.join(CACHE, sym + ".csv")
        if is_stale(path, max_age):
            missing.append(sym)
        elif os.path.getsize(path):
            df = pd.read_csv(path, parse_dates=["timestamp"], index_col="timestamp")
            series[col] = df["adjusted close"]
    if missing:
        print("{} series still missing; run the script again later: {}".format(len(missing), ", ".join(missing)))
        return
    prices = pd.DataFrame(series).sort_index()
    prices = prices[[c for c in SYMBOLS if c in prices]]
    prices.to_csv(OUT)
    print("wrote {}: {} months, {} series".format(OUT, len(prices), prices.shape[1]))


if __name__ == "__main__":
    main()
