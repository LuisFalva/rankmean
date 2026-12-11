# -*- coding: utf-8 -*-
"""
Compares vendor prices with Bloomberg's over the months they share, series by
series, using monthly returns. Needs a local copy of the original study data
(data.xlsx, licensed, not distributed with the repository).

    python validate_data.py                       # Tiingo (cache/tiingo_daily/)
    python validate_data.py --source alphavantage # Alpha Vantage (cache/alphavantage/)

Bloomberg holds price-only data while the vendors are dividend-adjusted, so in
dividend months the vendor return is higher by the dividend. The typical (median)
gap is therefore close to zero for a correct series, and the mean gap is roughly the
monthly dividend yield. Flags any series with correlation < 0.95 or a typical gap
above 1.5 points a month.
"""

import os
import sys

import pandas as pd

from fetch_data import CACHE, FOLDER, SYMBOLS, monthly


def main():
    source = sys.argv[sys.argv.index("--source") + 1] if "--source" in sys.argv else "tiingo"
    bbg = pd.read_excel("data.xlsx", "Hoja3", index_col=0)
    bbg = bbg.iloc[:-1]  # the last row is an unfinished month
    bbg.index = bbg.index.to_period("M")
    rows = []
    for col, sym in SYMBOLS.items():
        path = os.path.join(CACHE, FOLDER[source], sym + ".csv")
        if col not in bbg or not os.path.exists(path) or not os.path.getsize(path):
            continue
        vendor = monthly(open(path).read())
        vendor.index = vendor.index.to_period("M")
        both = pd.concat([bbg[col].pct_change(fill_method=None).rename("bbg"),
                          vendor.pct_change(fill_method=None).rename("vendor")], axis=1).dropna()
        if len(both) < 12:
            rows.append({"series": col, "symbol": sym, "months": len(both)})
            continue
        gap = (both["vendor"] - both["bbg"]).abs()
        rows.append({
            "series": col, "symbol": sym, "months": len(both),
            "correlation": both["bbg"].corr(both["vendor"]),
            "typical gap (pp)": gap.median() * 100,
            "p90 gap (pp)": gap.quantile(0.9) * 100,
            "mean dividend (pp/month)": (both["vendor"] - both["bbg"]).mean() * 100,
        })
    rep = pd.DataFrame(rows)
    if rep.empty:
        sys.exit("No cached {} series to compare.".format(source))
    rep["review"] = (rep["correlation"] < 0.95) | (rep["typical gap (pp)"] > 1.5) | rep["correlation"].isna()
    pd.set_option("display.width", 200)
    print("Source: {} against Bloomberg".format(source))
    print(rep.round(3).to_string(index=False))
    print("\n{} of {} series to review".format(int(rep["review"].sum()), len(rep)))


if __name__ == "__main__":
    main()
