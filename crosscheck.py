# -*- coding: utf-8 -*-
"""
Cross-checks the primary prices (Tiingo, prices.csv) against an independent vendor
(Alpha Vantage, cache/alphavantage/), series by series, on monthly returns.

    python crosscheck.py

Both vendors adjust for dividends and splits, so their monthly returns should agree
almost exactly. A series is flagged when the correlation falls below MIN_CORR or the
typical (median) monthly gap exceeds MAX_TYPICAL_GAP. Each publication records the
summary in its manifest.
"""

import os
import sys

import pandas as pd

import capture_model
from fetch_data import CACHE, SYMBOLS, monthly

MIN_CORR = 0.98
MAX_TYPICAL_GAP = 0.005  # 0.5 percentage points a month
MIN_MONTHS = 24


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
            rows.append({"symbol": sym, "months": 0})
            continue
        prim = primary[col].pct_change(fill_method=None)
        both = pd.concat([prim.rename("primary"), sec.rename("secondary")], axis=1).dropna()
        if len(both) < MIN_MONTHS:
            rows.append({"symbol": sym, "months": len(both)})
            continue
        gap = (both["primary"] - both["secondary"]).abs()
        rows.append({"symbol": sym, "months": len(both), "correlation": both["primary"].corr(both["secondary"]),
                     "typical_gap": gap.median(), "max_gap": gap.max(), "last_month": str(both.index[-1].date())})
    rep = pd.DataFrame(rows)
    for c in ["correlation", "typical_gap", "max_gap", "last_month"]:
        if c not in rep:
            rep[c] = pd.NA
    checked = rep["correlation"].notna()
    rep["flag"] = checked & ((rep["correlation"] < MIN_CORR) | (rep["typical_gap"] > MAX_TYPICAL_GAP))
    return rep


def summary(rep):
    checked = rep[rep["correlation"].notna()]
    return {
        "secondary_source": "Alpha Vantage TIME_SERIES_MONTHLY_ADJUSTED",
        "series_compared": int(len(checked)),
        "series_without_secondary_data": int(len(rep) - len(checked)),
        "series_flagged": sorted(checked.loc[checked["flag"], "symbol"].tolist()),
        "lowest_correlation": round(float(checked["correlation"].min()), 4) if len(checked) else None,
        "largest_typical_gap_pp": round(float(checked["typical_gap"].max() * 100), 3) if len(checked) else None,
        "thresholds": {"min_correlation": MIN_CORR, "max_typical_gap_pp": MAX_TYPICAL_GAP * 100},
    }


def main():
    primary = pd.read_csv(capture_model.PRICES, index_col=0, parse_dates=True)
    rep = compare(primary)
    pd.set_option("display.width", 200)
    view = rep.copy()
    view["typical_gap"] = view["typical_gap"].astype(float) * 100
    view["max_gap"] = view["max_gap"].astype(float) * 100
    print(view.rename(columns={"typical_gap": "typical gap (pp)", "max_gap": "max gap (pp)"}).round(3).to_string(index=False))
    s = summary(rep)
    print("\n{} series compared, {} without secondary data, flagged: {}".format(
        s["series_compared"], s["series_without_secondary_data"], ", ".join(s["series_flagged"]) or "none"))
    sys.exit(1 if s["series_flagged"] else 0)


if __name__ == "__main__":
    main()
