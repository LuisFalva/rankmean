# -*- coding: utf-8 -*-
"""
Downloads the data behind rankmean and builds the monthly price tables.

    python fetch_data.py                            # every source, only what is missing
    python fetch_data.py --source tiingo            # one source: tiingo | alphavantage | fred
    python fetch_data.py --max-age-days 20          # also refetch anything older than 20 days
    python fetch_data.py --offline                  # only rebuild the price tables from the cache

Sources:
- Tiingo (primary): daily end-of-day prices adjusted for dividends and splits, cached
  in cache/tiingo_daily/. Builds prices.csv (month-end closes, the table the model
  uses), prices_daily.csv (daily closes, to measure each published list from the day
  it was published) and benchmarks.csv (ACWI, a second benchmark outside the universe).
- Alpha Vantage (secondary): monthly adjusted prices from an independent vendor.
  Builds prices_alphavantage.csv, used only to cross-check Tiingo (crosscheck.py).
- FRED (Federal Reserve Bank of St. Louis): TB3MS, the 3-month Treasury bill rate,
  used as the risk-free rate. No key needed.

API keys come from TIINGO_API_KEY / ALPHAVANTAGE_API_KEY, or from the macOS
Keychain (services tiingo-api-key / alphavantage-api-key). Free plans cap requests:
every series is cached in cache/<source>/ and reruns only request what is missing.
Vendor data is never committed to the repo (see .gitignore).
"""

import io
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import pandas as pd

from universe import SYMBOLS  # noqa: F401  (re-exported for the other scripts)

CACHE = "cache"
OUT = {"tiingo": "prices.csv", "alphavantage": "prices_alphavantage.csv"}
FOLDER = {"tiingo": "tiingo_daily", "alphavantage": "alphavantage"}  # daily Tiingo data since 2026-12
EXTRA = {"tiingo": {"ACWI": "ACWI"}}  # benchmarks outside the universe: column -> ticker
DAILY_OUT = "prices_daily.csv"
BENCH_OUT = "benchmarks.csv"
FRED_SERIES = "TB3MS"
RF_PATH = os.path.join(CACHE, "fred", FRED_SERIES + ".csv")
START = "1999-01-01"
# Free plans: Tiingo ~50 requests an hour, Alpha Vantage 5 a minute and 25 a day.
# Tiingo is requested in a burst; when the hourly allowance runs out the run waits for it
# to renew (up to WAIT_LIMIT times) instead of pacing every request. Alpha Vantage stops
# at its daily limit and resumes on the next run.
PAUSE_S = {"tiingo": 1, "alphavantage": 13}
WAIT_ON_LIMIT_S = {"tiingo": 62 * 60}
WAIT_LIMIT = 2


class RateLimited(Exception):
    pass


def api_key(env, keychain_service):
    key = os.environ.get(env)
    if key:
        return key
    try:
        return subprocess.check_output(["security", "find-generic-password", "-s", keychain_service, "-w"],
                                       text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def get(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": "rankmean/1.0", **(headers or {})})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8")


# ---------- vendors: each returns a CSV text with columns date, adj_close (or None if unknown) ----------

def fetch_tiingo(symbol, key):
    q = urllib.parse.urlencode({"startDate": START, "format": "json"})  # daily closes
    try:
        body = get("https://api.tiingo.com/tiingo/daily/{}/prices?{}".format(symbol.lower(), q),
                   {"Authorization": "Token " + key})
    except urllib.error.HTTPError as e:
        if e.code == 429:
            raise RateLimited("Tiingo request allowance used up")
        if e.code == 404:
            return None
        raise
    rows = json.loads(body)
    if isinstance(rows, dict):  # error payloads come back as an object
        detail = str(rows.get("detail", rows))
        if "allocation" in detail.lower() or "limit" in detail.lower():
            raise RateLimited(detail)
        return None
    df = pd.DataFrame(rows)
    if df.empty:
        return None
    return df[["date", "adjClose"]].rename(columns={"adjClose": "adj_close"}).to_csv(index=False)


def fetch_alphavantage(symbol, key):
    q = urllib.parse.urlencode({"function": "TIME_SERIES_MONTHLY_ADJUSTED", "symbol": symbol, "datatype": "csv", "apikey": key})
    body = get("https://www.alphavantage.co/query?" + q)
    if body.startswith("timestamp"):
        df = pd.read_csv(io.StringIO(body))
        return df[["timestamp", "adjusted close"]].rename(columns={"timestamp": "date", "adjusted close": "adj_close"}).to_csv(index=False)
    if "Invalid API call" in body:
        return None
    raise RateLimited(body.replace(key, "***").strip()[:200])


VENDORS = {
    "tiingo": (fetch_tiingo, "TIINGO_API_KEY", "tiingo-api-key"),
    "alphavantage": (fetch_alphavantage, "ALPHAVANTAGE_API_KEY", "alphavantage-api-key"),
}


# ---------- cache ----------

def migrate_old_cache():
    """Alpha Vantage files used to live directly in cache/: move them, keeping their dates."""
    old = [f for f in os.listdir(CACHE) if f.endswith(".csv")] if os.path.isdir(CACHE) else []
    if not old:
        return
    dest = os.path.join(CACHE, "alphavantage")
    os.makedirs(dest, exist_ok=True)
    for f in old:
        src = os.path.join(CACHE, f)
        if f == "TREASURY_3M.csv":
            os.remove(src)  # replaced by FRED
            continue
        body = open(src).read()
        if body.startswith("timestamp"):
            df = pd.read_csv(io.StringIO(body))
            body = df[["timestamp", "adjusted close"]].rename(columns={"timestamp": "date", "adjusted close": "adj_close"}).to_csv(index=False)
        st = os.stat(src)
        open(os.path.join(dest, f), "w").write(body)
        os.utime(os.path.join(dest, f), (st.st_atime, st.st_mtime))
        os.remove(src)


def is_stale(path, max_age_days):
    if not os.path.exists(path):
        return True
    if max_age_days is None or os.path.getsize(path) == 0:  # empty = the vendor has no data
        return False
    return time.time() - os.path.getmtime(path) > max_age_days * 86400


def monthly(csv_text):
    """Month-end series: one row per month, dated at the last business day, without the current month."""
    df = pd.read_csv(io.StringIO(csv_text), parse_dates=["date"])
    df["date"] = pd.to_datetime(df["date"], utc=True).dt.tz_localize(None)
    s = df.set_index("date")["adj_close"].astype(float).sort_index()
    s = s.groupby(s.index.to_period("M")).last()
    s = s[s.index < pd.Period(pd.Timestamp.today(), "M")]  # the current month has not closed
    ends = s.index.to_timestamp(how="end").normalize()
    s.index = pd.DatetimeIndex([pd.offsets.BMonthEnd().rollback(d) for d in ends])
    return s


def update_vendor(source, max_age):
    fetch, env, service = VENDORS[source]
    folder = os.path.join(CACHE, FOLDER[source])
    os.makedirs(folder, exist_ok=True)
    key = api_key(env, service)
    if not key:
        print("{}: no API key ({} or Keychain {}); skipped".format(source, env, service))
        return
    wanted = list(SYMBOLS.values()) + list(EXTRA.get(source, {}).values())
    pending = [s for s in wanted if is_stale(os.path.join(folder, s + ".csv"), max_age)]
    pending.sort(key=lambda s: os.path.getmtime(os.path.join(folder, s + ".csv")) if os.path.exists(os.path.join(folder, s + ".csv")) else 0)
    if "--first" in sys.argv:  # e.g. the benchmark and the current list, so they are verified first
        first = [s for s in sys.argv[sys.argv.index("--first") + 1].split(",") if s in pending]
        pending = first + [s for s in pending if s not in first]
    waits = 0
    i = 0
    while i < len(pending):  # oldest first: when the allowance runs out, the next run resumes here
        sym = pending[i]
        try:
            body = fetch(sym, key)
        except RateLimited as e:
            if source in WAIT_ON_LIMIT_S and waits < WAIT_LIMIT and "--no-wait" not in sys.argv:
                waits += 1
                print("{}: allowance used up after {} requests; waiting {} min for it to renew".format(
                    source, i, WAIT_ON_LIMIT_S[source] // 60), flush=True)
                time.sleep(WAIT_ON_LIMIT_S[source])
                continue
            print("{}: stopped, {}".format(source, e))
            break
        open(os.path.join(folder, sym + ".csv"), "w").write(body or "")
        print("{}: {} {}".format(source, "ok" if body else "no data", sym), flush=True)
        i += 1
        time.sleep(PAUSE_S[source])
    build_table(source, max_age)


def daily(csv_text):
    """Daily series, one row per trading day."""
    df = pd.read_csv(io.StringIO(csv_text), parse_dates=["date"])
    df["date"] = pd.to_datetime(df["date"], utc=True).dt.tz_localize(None).dt.normalize()
    return df.set_index("date")["adj_close"].astype(float).sort_index().groupby(level=0).last()


def build_table(source, max_age):
    folder = os.path.join(CACHE, FOLDER[source])
    extra = EXTRA.get(source, {})
    series, days, missing = {}, {}, []
    for col, sym in list(SYMBOLS.items()) + list(extra.items()):
        path = os.path.join(folder, sym + ".csv")
        if is_stale(path, max_age) or not os.path.getsize(path):
            missing.append(sym)
        else:
            text = open(path).read()
            series[col] = monthly(text)
            if source == "tiingo":
                days[col] = daily(text)
    if missing:
        print("{}: {} series missing, stale or empty; no table written: {}".format(
            source, len(missing), ", ".join(missing)))
        raise SystemExit(1)
    prices = pd.DataFrame({c: s for c, s in series.items() if c in SYMBOLS}).sort_index()
    prices = prices[[c for c in SYMBOLS if c in prices]]
    prices.to_csv(OUT[source])
    print("{}: wrote {}: {} months, {} series".format(source, OUT[source], len(prices), prices.shape[1]))
    if source == "tiingo":
        table = pd.DataFrame(days).sort_index()
        table = table.loc[table.iloc[:, 0].first_valid_index():]  # from the benchmark's first day
        table.to_csv(DAILY_OUT)
        pd.DataFrame({c: series[c] for c in extra if c in series}).sort_index().to_csv(BENCH_OUT)
        print("{}: wrote {} ({} days) and {}".format(source, DAILY_OUT, len(table), BENCH_OUT))


def update_fred(max_age):
    if not is_stale(RF_PATH, max_age):
        return
    os.makedirs(os.path.dirname(RF_PATH), exist_ok=True)
    body = get("https://fred.stlouisfed.org/graph/fredgraph.csv?" + urllib.parse.urlencode({"id": FRED_SERIES}))
    if not body.startswith("observation_date"):
        print("fred: unexpected reply; kept the previous file")
        return
    open(RF_PATH, "w").write(body)
    print("fred: ok", FRED_SERIES)


def main():
    max_age = int(sys.argv[sys.argv.index("--max-age-days") + 1]) if "--max-age-days" in sys.argv else None
    source = sys.argv[sys.argv.index("--source") + 1] if "--source" in sys.argv else "all"
    os.makedirs(CACHE, exist_ok=True)
    migrate_old_cache()
    if "--offline" in sys.argv:
        for vendor in ("tiingo", "alphavantage"):
            build_table(vendor, max_age)
        return
    if source in ("fred", "all"):
        update_fred(max_age)
    for vendor in ("tiingo", "alphavantage"):
        if source in (vendor, "all"):
            update_vendor(vendor, max_age)


if __name__ == "__main__":
    main()
