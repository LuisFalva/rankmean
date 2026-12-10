"""Multi-asset experiment (rejected): the published method on a universe widened with bonds,
commodities, real estate and bitcoin. See documentation/EXPERIMENTS.md.

Run from the repository root, after fetch_data.py has built prices.csv:

    python experiments/multiasset.py            # downloads the extra series once, then runs
    python experiments/multiasset.py --offline  # uses cache/experiment/ only

Never imported by the published pipeline; its data lives in cache/experiment/, outside prices.csv.
"""
import json
import os
import sys
import time
import urllib.parse

import numpy as np
import pandas as pd

sys.path.insert(0, os.getcwd())
import capture_model as cm  # noqa: E402
import fetch_data as fd  # noqa: E402

DIR = os.path.join("cache", "experiment")

NEW = {"SHY": "Bonds", "IEF": "Bonds", "TLT": "Bonds", "TIP": "Bonds", "LQD": "Bonds", "HYG": "Bonds", "EMB": "Bonds",
       "DBC": "Commodities", "USO": "Commodities", "DBA": "Commodities", "VNQ": "Real estate", "VNQI": "Real estate",
       "BTC": "Crypto"}
def download():
    """Monthly ETF prices and daily bitcoin (Tiingo crypto, aggregated across exchanges)."""
    os.makedirs(DIR, exist_ok=True)
    key = fd.api_key("TIINGO_API_KEY", "tiingo-api-key")
    for s in [s for s in NEW if s != "BTC"] + ["AGG"]:
        p = os.path.join(DIR, s + ".csv")
        if not os.path.exists(p):
            csv = fd.fetch_tiingo(s, key)
            if csv is None:
                sys.exit("No Tiingo data for " + s)
            open(p, "w").write(csv)
            time.sleep(1)
    p = os.path.join(DIR, "BTC.csv")
    if not os.path.exists(p):
        q = urllib.parse.urlencode({"tickers": "btcusd", "startDate": "2011-01-01", "resampleFreq": "1day"})
        rows = json.loads(fd.get("https://api.tiingo.com/tiingo/crypto/prices?" + q, {"Authorization": "Token " + key}))[0]["priceData"]
        pd.DataFrame(rows)[["date", "close"]].rename(columns={"close": "adj_close"}).to_csv(p, index=False)


if "--offline" not in sys.argv:
    download()

EXISTING_COMMOD = {"GC1 Comdty": "Commodities", "SLV US EQUITY": "Commodities", "PA1 COMB Comdty": "Commodities"}

base = cm.load_prices(av=True)
extra = pd.DataFrame({s: fd.monthly(open(os.path.join(DIR, s + ".csv")).read()) for s in list(NEW) + ["AGG"]})
extra.index = pd.DatetimeIndex(extra.index)
allp = base.join(extra, how="left")
agg = allp.pop("AGG")
asset_class = {c: NEW.get(c, EXISTING_COMMOD.get(c, "Equities")) for c in allp.columns[1:]}


def min_history(prices, months=36):
    """A series becomes eligible only after `months` months of prices."""
    out = prices.copy()
    for c in out.columns[1:]:
        first = out[c].first_valid_index()
        if first is not None:
            out.loc[out.index < first + pd.DateOffset(months=months), c] = np.nan
    return out


variants = {
    "A. Equities (current list)": base,
    "B. Multi-asset": allp,
    "C. Multi-asset, no bitcoin": allp.drop(columns=["BTC"]),
    "D. Multi-asset, 36-month minimum": min_history(allp),
}
res = {k: cm.backtest(v) for k, v in variants.items()}
idx = res["A. Equities (current list)"]["port_net"].index
rf, _ = cm.load_rf(idx)
bmk = res["A. Equities (current list)"]["bmk"].loc[idx]
r6040 = (0.6 * bmk + 0.4 * agg.pct_change(fill_method=None).reindex(idx))
series = {k: r["port_net"].loc[idx] for k, r in res.items()}
series.update({"ACWX (global stocks)": bmk, "60/40 (ACWX + AGG bonds)": r6040})

down = bmk < 0
rows = {}
for k, s in series.items():
    st = cm.stats(s, rf)
    g = (1 + s).groupby(s.index.year).prod() - 1
    rows[k] = {
        "Return/yr": st["annualized return"], "Vol": st["annualized volatility"], "Sharpe": st["Sharpe"],
        "Sortino": st["Sortino"], "Max DD": st["max drawdown"], "Worst month": s.min(),
        "Avg down month": s[down].mean(), "Avg up month": s[~down].mean(), "2022": g.get(2022), "2020": g.get(2020),
        "Sharpe 10-17": cm.sharpe(s.loc[:"2017"], rf), "Sharpe 18-26": cm.sharpe(s.loc["2018":], rf),
        "Turnover": res[k]["turnover"].mean() if k in res else np.nan,
    }
t = pd.DataFrame(rows).T
pct = ["Return/yr", "Vol", "Max DD", "Worst month", "Avg down month", "Avg up month", "2022", "2020", "Turnover"]
fmt = t.copy().astype(object)
for c in t.columns:
    fmt[c] = t[c].map(lambda x: "" if pd.isna(x) else ("{:+.1f}%".format(x * 100) if c in pct else "{:.2f}".format(x)))
print("Period:", idx[0].date(), "to", idx[-1].date(), "|", len(idx), "months | net of 10 bp/side")
print(fmt.to_string())

for k in ["B. Multi-asset", "D. Multi-asset, 36-month minimum"]:
    r = res[k]
    sel = (r["rank_now"].shift(1) <= cm.TOP_N).loc[idx]
    share = {}
    for regime, mask in [("after up month", bmk.shift(1).loc[idx] > 0), ("after down month", bmk.shift(1).loc[idx] < 0)]:
        held = sel[mask]
        counts = held.T.groupby(pd.Series(asset_class)).sum().T.sum() / held.values.sum()
        share[regime] = counts
    print("\n{} - share of list slots by asset class:".format(k))
    print((pd.DataFrame(share) * 100).round(1).to_string())
    print("Bitcoin on the list in {} of {} months".format(int(sel["BTC"].sum()) if "BTC" in sel else 0, len(sel)))

out = os.path.join(DIR, "multiasset_returns.csv")
pd.DataFrame(series).to_csv(out)
print("\nMonthly returns written to", out)
