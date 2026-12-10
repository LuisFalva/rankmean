"""Markov regime experiment: replace the hard switch between up and down capture with a blend
weighted by the probability that the market rises next month. See documentation/EXPERIMENTS.md.

Run from the repository root, after fetch_data.py has built prices.csv:

    python experiments/markov.py

Variants, all with the published code's captures, top 10, equal weights, warm-up and costs:
  A  published: rank by up capture after a rising month, by down capture after a falling one
  B  always up capture
  C  always down capture
  D  Markov blend: score = p * up-rank + (1 - p) * down-rank, p = P(up next | this month's
     direction), estimated each month from the transitions seen so far (Laplace prior)
  E  unconditional blend: the same, with p = P(up) seen so far (no Markov memory)

Every probability and rank at month t uses data up to t only; the list is held in t + 1.
Variant D is recorded every month as the shadow list (shadow.py), not published as a list.
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.getcwd())
import capture_model as cm  # noqa: E402
from shadow import blend_rank as blend, transition_probabilities  # noqa: E402


def portfolio(rank_now, stocks, est_window=cm.EST_WINDOW, top_n=cm.TOP_N, cost_bps=cm.COST_BPS):
    """Same formulas as capture_model.backtest, for any ranking (1 = best)."""
    selected = rank_now.shift(1) <= top_n
    port = stocks.where(selected).mean(axis=1).iloc[est_window:]
    held = selected.loc[port.index]
    changed = (held & ~held.shift(1, fill_value=False)).sum(axis=1)
    turnover = (changed / held.sum(axis=1).replace(0, np.nan)).fillna(0.0)
    turnover.iloc[0] = 1.0
    return port - 2 * turnover * cost_bps / 10_000, turnover


res = cm.backtest(cm.load_prices(av=True))
stocks, bmk = res["stocks"], res["bmk"]
available = stocks.notna()
rank_up = res["up_capture"].where(available).rank(axis=1, ascending=False, method="first")
rank_down = res["down_capture"].where(available).rank(axis=1, ascending=True, method="first")

p_uu, p_du = transition_probabilities(bmk)
p_markov = p_uu.where(bmk > 0, p_du)  # probability of a rising month next, given this month
p_uncond = ((bmk > 0).cumsum() + 1) / (np.arange(1, len(bmk) + 1) + 2)

variants = {
    "A. Published (hard switch)": res["rank_now"],
    "B. Always up capture": rank_up,
    "C. Always down capture": rank_down,
    "D. Markov blend": blend(res, p_markov),
    "E. Unconditional blend": blend(res, pd.Series(p_uncond, index=bmk.index)),
}
runs = {k: portfolio(r, stocks) for k, r in variants.items()}
idx = runs["A. Published (hard switch)"][0].index
rf, _ = cm.load_rf(idx)
base = runs["A. Published (hard switch)"][0]

rows = {}
for k, (r, t) in runs.items():
    r = r.loc[idx]
    st = cm.stats(r, rf)
    diff = (r - base.loc[idx]).dropna()
    rows[k] = {
        "Return/yr": st["annualized return"], "Vol": st["annualized volatility"], "Sharpe": st["Sharpe"],
        "Sortino": st["Sortino"], "Max DD": st["max drawdown"], "Turnover": t.mean(),
        "Sharpe 10-17": cm.sharpe(r.loc[:"2017"], rf), "Sharpe 18-26": cm.sharpe(r.loc["2018":], rf),
        "t vs A": diff.mean() / diff.std() * np.sqrt(len(diff)) if diff.std() > 0 else np.nan,
    }
for name, s in [("ACWX", bmk.loc[idx]), ("Universe, equal-weighted", stocks.loc[idx].mean(axis=1))]:
    st = cm.stats(s, rf)
    rows[name] = {"Return/yr": st["annualized return"], "Vol": st["annualized volatility"], "Sharpe": st["Sharpe"],
                  "Sortino": st["Sortino"], "Max DD": st["max drawdown"],
                  "Sharpe 10-17": cm.sharpe(s.loc[:"2017"], rf), "Sharpe 18-26": cm.sharpe(s.loc["2018":], rf)}

t = pd.DataFrame(rows).T
pct = {"Return/yr", "Vol", "Max DD", "Turnover"}
out = t.copy().astype(object)
for c in t.columns:
    out[c] = t[c].map(lambda x: "" if pd.isna(x) else ("{:+.1f}%".format(x * 100) if c in pct else "{:.2f}".format(x)))
print("Period:", idx[0].date(), "to", idx[-1].date(), "|", len(idx), "months | net of", cm.COST_BPS, "bp/side")
up = bmk > 0
print("Market: P(up) = {:.2f}, P(up | up) = {:.2f}, P(up | down) = {:.2f}, last month's sign right {:.0%} of months".format(
    up.mean(), p_uu.iloc[-1], p_du.iloc[-1], (up == up.shift(1)).iloc[1:].mean()))
print(out.to_string())
print("\n't vs A' is the t-statistic of the monthly return difference against the published method (|t| > 2: unlikely to be chance).")

os.makedirs(os.path.join("cache", "experiment"), exist_ok=True)
path = os.path.join("cache", "experiment", "markov_returns.csv")
pd.DataFrame({k: r.loc[idx] for k, (r, _) in runs.items()}).to_csv(path)
print("Monthly returns written to", path)
