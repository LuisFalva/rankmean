# -*- coding: utf-8 -*-
"""
Compares Alpha Vantage prices (cache/) with Bloomberg's (data.xlsx, sheet Hoja3)
over the months they share, series by series, using monthly returns.

    python validate_data.py

Bloomberg holds price-only data while Alpha Vantage is dividend-adjusted, so the
expected mean gap is the monthly dividend (about 0-0.5%). To compare like with like,
the typical gap is measured only on months without a dividend.
Flags any series with correlation < 0.95 or a typical gap > 1.5 points a month.
"""

import os

import numpy as np
import pandas as pd

from fetch_data import SYMBOLS, CACHE

bbg = pd.read_excel("data.xlsx", "Hoja3", index_col=0)
bbg = bbg.iloc[:-1]  # the last row is an unfinished month
bbg.index = bbg.index.to_period("M")
rows = []
for col, sym in SYMBOLS.items():
    path = os.path.join(CACHE, sym + ".csv")
    if not os.path.exists(path) or not os.path.getsize(path):
        continue
    av = pd.read_csv(path, parse_dates=["timestamp"], index_col="timestamp").sort_index()
    av.index = av.index.to_period("M")
    av = av[~av.index.duplicated(keep="last")]
    r_bbg = bbg[col].pct_change(fill_method=None)
    r_av = av["adjusted close"].pct_change(fill_method=None)
    div_months = av["dividend amount"] > 0
    both = pd.concat([r_bbg.rename("bbg"), r_av.rename("av"), div_months.rename("div")], axis=1).dropna()
    if len(both) < 12:
        rows.append({"series": col, "symbol": sym, "months": len(both)})
        continue
    nodiv = both[~both["div"].astype(bool)]
    diff = (nodiv["av"] - nodiv["bbg"]).abs()
    rows.append({
        "series": col, "symbol": sym, "months": len(both),
        "correlation": both["bbg"].corr(both["av"]),
        "typical gap (pp)": diff.median() * 100 if len(nodiv) else np.nan,
        "p90 gap (pp)": diff.quantile(0.9) * 100 if len(nodiv) else np.nan,
        "mean dividend (pp/month)": (both["av"] - both["bbg"]).mean() * 100,
    })
rep = pd.DataFrame(rows)
rep["review"] = (rep["correlation"] < 0.95) | (rep["typical gap (pp)"] > 1.5) | rep["correlation"].isna()
pd.set_option("display.width", 200)
print(rep.round(3).to_string(index=False))
print("\n{} of {} series to review".format(int(rep["review"].sum()), len(rep)))
