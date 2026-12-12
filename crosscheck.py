# -*- coding: utf-8 -*-
"""
Cross-checks the primary prices (Tiingo, prices.csv) against an independent vendor
(Alpha Vantage, cache/alphavantage/), series by series, on monthly returns.

    python crosscheck.py

Both vendors adjust for dividends and splits, so their monthly returns should agree
almost exactly. A series is flagged when the correlation falls below MIN_CORR or the
typical (median) monthly gap exceeds MAX_TYPICAL_GAP. Each publication records the
summary in its manifest, and publish.py refuses to publish while:
- any series in the universe is flagged, or
- the latest month of the benchmark or of a list member is not confirmed by the second
  vendor, or differs by more than MAX_LAST_GAP (verify_list).

    python crosscheck.py --list-symbols   # benchmark and current list, to fetch first
"""

import os
import sys

import pandas as pd

import capture_model
from fetch_data import CACHE, SYMBOLS, monthly

MIN_CORR = 0.98
MAX_TYPICAL_GAP = 0.005  # 0.5 percentage points a month
MIN_MONTHS = 24
MAX_LAST_GAP = 0.01  # 1 percentage point in the month that sets the list


def secondary_returns(symbol, folder=os.path.join(CACHE, "alphavantage")):
    path = os.path.join(folder, symbol + ".csv")
    if not os.path.exists(path) or not os.path.getsize(path):
        return None
    return monthly(open(path).read()).pct_change(fill_method=None)


def compare(primary, secondary_of=secondary_returns):
    """primary: month-end prices (columns as in SYMBOLS). Returns one row per series."""
    rows = []
    for col in primary.columns:
        sym = SYMBOLS.get(col, col)
        sec = secondary_of(sym)
        if sec is None:
            rows.append({"symbol": sym, "months": 0, "status": "missing"})
            continue
        prim = primary[col].pct_change(fill_method=None)
        both = pd.concat([prim.rename("primary"), sec.rename("secondary")], axis=1).dropna()
        if len(both) < MIN_MONTHS:
            rows.append({"symbol": sym, "months": len(both), "status": "insufficient"})
            continue
        gap = (both["primary"] - both["secondary"]).abs()
        correlation = both["primary"].corr(both["secondary"])
        typical_gap = gap.median()
        status = "mismatch" if pd.isna(correlation) or correlation < MIN_CORR or typical_gap > MAX_TYPICAL_GAP else "ok"
        rows.append({"symbol": sym, "months": len(both), "correlation": correlation,
                     "typical_gap": typical_gap, "max_gap": gap.max(),
                     "last_month": str(both.index[-1].date()), "status": status})
    rep = pd.DataFrame(rows)
    for c in ["correlation", "typical_gap", "max_gap", "last_month"]:
        if c not in rep:
            rep[c] = pd.NA
    rep["status"] = rep.get("status", pd.Series(index=rep.index, dtype=str)).fillna("missing")
    rep["flag"] = rep["status"].eq("mismatch")
    return rep


def verify_list(primary, columns, as_of, secondary_of=secondary_returns):
    """Problems that block publication: for each column (benchmark and list members), the
    second vendor must have the return of the month `as_of` and agree within MAX_LAST_GAP."""
    problems = []
    for col in columns:
        sym = SYMBOLS.get(col, col)
        sec = secondary_of(sym)
        prim = primary[col].pct_change(fill_method=None)
        month = pd.Period(as_of, "M")
        s = sec[sec.index.to_period("M") == month] if sec is not None else pd.Series(dtype=float)
        p = prim[prim.index.to_period("M") == month]
        if s.dropna().empty or p.dropna().empty:
            problems.append("{}: {} not yet confirmed by the second vendor".format(sym, month))
            continue
        gap = abs(float(p.dropna().iloc[-1]) - float(s.dropna().iloc[-1]))
        if gap > MAX_LAST_GAP:
            problems.append("{}: {} return differs by {:.2f} pp between vendors".format(sym, month, gap * 100))
    return problems


def list_symbols():
    """Benchmark and the current top list (vendor tickers), in that order."""
    res = capture_model.backtest(capture_model.load_prices(av=True))
    cols = [res["bmk"].name] + capture_model.top_picks(res["rank_now"])
    return [SYMBOLS.get(c, c) for c in cols]


def summary(rep):
    checked = rep[rep["status"].isin(["ok", "mismatch"])]
    correlations = checked["correlation"].dropna()
    return {
        "secondary_source": "Alpha Vantage TIME_SERIES_MONTHLY_ADJUSTED",
        "series_compared": int(len(checked)),
        "series_confirmed": int(rep["status"].eq("ok").sum()),
        "series_without_secondary_data": int(rep["status"].eq("missing").sum()),
        "series_insufficient_history": int(rep["status"].eq("insufficient").sum()),
        "series_flagged": sorted(checked.loc[checked["flag"], "symbol"].tolist()),
        "lowest_correlation": round(float(correlations.min()), 4) if len(correlations) else None,
        "largest_typical_gap_pp": round(float(checked["typical_gap"].max() * 100), 3) if len(checked) else None,
        "thresholds": {"minimum_overlapping_months": MIN_MONTHS, "min_correlation": MIN_CORR,
                       "max_typical_gap_pp": MAX_TYPICAL_GAP * 100},
    }


def main():
    if "--list-symbols" in sys.argv:
        print(",".join(list_symbols()))
        return
    primary = pd.read_csv(capture_model.PRICES, index_col=0, parse_dates=True)
    rep = compare(primary)
    pd.set_option("display.width", 200)
    view = rep.copy()
    view["typical_gap"] = view["typical_gap"].astype(float) * 100
    view["max_gap"] = view["max_gap"].astype(float) * 100
    print(view.rename(columns={"typical_gap": "typical gap (pp)", "max_gap": "max gap (pp)"}).round(3).to_string(index=False))
    s = summary(rep)
    print("\n{} series compared, {} without secondary data, {} with fewer than {} months, mismatches: {}".format(
        s["series_compared"], s["series_without_secondary_data"], s["series_insufficient_history"],
        MIN_MONTHS, ", ".join(s["series_flagged"]) or "none"))
    sys.exit(1 if s["series_without_secondary_data"] or s["series_insufficient_history"] or s["series_flagged"] else 0)


if __name__ == "__main__":
    main()
