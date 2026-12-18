"""Capture-definition experiments: the three checks listed as planned in documentation/EXPERIMENTS.md.

Run from the repository root, after fetch_data.py has built prices.csv:

    python experiments/capture_variants.py

Variants, all with the published code's switch rule, 12-observation minimum, top 10, equal weights, warm-up and costs:
  A  published: expanding median of monthly ratios (stock return / benchmark return)
  B  standard capture (Morningstar): geometric mean return of the stock in the benchmark's up
     (or down) months divided by the benchmark's geometric mean over the same months, expanding
  C  published ratios, trailing 36-month window instead of expanding
  D  published ratios, trailing 60-month window
  E  standard capture, trailing 60-month window
  F  published list, but a held security that stops trading returns -100% in its first month
     without a price (the published backtest withholds that month instead)

Every capture at month t uses data up to t only; the list is held in t + 1.
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.getcwd())
import capture_model as cm  # noqa: E402
from significance import paired_t  # noqa: E402

MIN_OBS = cm.MIN_REGIME_OBSERVATIONS  # rising (falling) months a capture needs, as in the published model


def portfolio(rank_now, stocks, bmk, est_window=cm.EST_WINDOW, top_n=cm.TOP_N, cost_bps=cm.COST_BPS):
    """Same formulas as capture_model.backtest, for any ranking (1 = best): a month with no
    signal keeps the previous list, and a month with a held name missing its price is withheld."""
    has_regime = (bmk > 0) | (bmk < 0)
    selected = rank_now.shift(1) <= top_n
    no_previous_signal = ~has_regime.shift(1, fill_value=False)
    selected = selected.where(~no_previous_signal, selected.shift(1, fill_value=False), axis=0)
    port = stocks.where(selected).mean(axis=1).where((~selected | stocks.notna()).all(axis=1) & selected.any(axis=1))
    port = port.iloc[est_window:]
    held = selected.loc[port.index]
    changed = (held & ~held.shift(1, fill_value=False)).sum(axis=1)
    turnover = (changed / held.sum(axis=1).replace(0, np.nan)).fillna(0.0)
    turnover.iloc[0] = 1.0
    return port - 2 * turnover * cost_bps / 10_000, turnover, selected


def switch_rank(captures, stocks, bmk):
    """The published rule: up capture after a rising month, down capture after a falling one."""
    (up_capt, up_n), (down_capt, down_n) = captures
    up_capt, down_capt = up_capt.where(up_n >= MIN_OBS), down_capt.where(down_n >= MIN_OBS)
    available = stocks.notna() & up_capt.notna() & down_capt.notna()
    rank_up = up_capt.where(available).rank(axis=1, ascending=False, method="first")
    rank_down = down_capt.where(available).rank(axis=1, ascending=True, method="first")
    return rank_up.where(bmk > 0, rank_down, axis=0).where((bmk > 0) | (bmk < 0), axis=0)


def median_capture(stocks, bmk, window=None):
    """(capture, observations) for rising and falling months, expanding or trailing."""
    ratio = stocks.div(bmk, axis=0)
    out = []
    for mask in (bmk > 0, bmk < 0):
        r = ratio.where(mask, axis=0)
        if window is None:
            out.append((r.expanding().median(), r.notna().cumsum()))
        else:
            out.append((r.rolling(window, min_periods=1).median(), r.notna().rolling(window, min_periods=1).sum()))
    return out


def standard_capture(stocks, bmk, window=None):
    """Geometric-mean capture, each stock against the benchmark over the months it traded."""
    log_s = np.log1p(stocks)
    log_b = pd.DataFrame({c: np.log1p(bmk) for c in stocks.columns})
    out = []
    for mask in (bmk > 0, bmk < 0):
        m = stocks.notna().mul(mask, axis=0).astype(bool)
        s, b, n = log_s.where(m, 0.0), log_b.where(m, 0.0), m.astype(float)
        if window is None:
            s, b, n = s.cumsum(), b.cumsum(), n.cumsum()
        else:
            s, b, n = (x.rolling(window, min_periods=1).sum() for x in (s, b, n))
        gs, gb = np.expm1(s / n), np.expm1(b / n)
        out.append(((gs / gb).where(gb.abs() > 1e-9), n))
    return out


def stopped_as_loss(stocks):
    """-100% in the first month without a price after a series' last price (if not at the end)."""
    s = stocks.copy()
    for c in s:
        pos = s.index.get_loc(s[c].last_valid_index())
        if pos + 1 < len(s):
            s.iloc[pos + 1, s.columns.get_loc(c)] = -1.0
    return s


res = cm.backtest(cm.load_prices(av=True))
stocks, bmk = res["stocks"], res["bmk"]

variants = {
    "A. Published (expanding median)": (switch_rank(median_capture(stocks, bmk), stocks, bmk), stocks),
    "B. Standard capture, expanding": (switch_rank(standard_capture(stocks, bmk), stocks, bmk), stocks),
    "C. Median, trailing 36 months": (switch_rank(median_capture(stocks, bmk, 36), stocks, bmk), stocks),
    "D. Median, trailing 60 months": (switch_rank(median_capture(stocks, bmk, 60), stocks, bmk), stocks),
    "E. Standard, trailing 60 months": (switch_rank(standard_capture(stocks, bmk, 60), stocks, bmk), stocks),
    "F. Published, stopped = -100%": (res["rank_now"], stopped_as_loss(stocks)),
}
runs = {k: portfolio(r, s, bmk) for k, (r, s) in variants.items()}
base_key = "A. Published (expanding median)"
idx = runs[base_key][0].index
assert np.allclose(runs[base_key][0], res["port_net"].loc[idx], equal_nan=True), "variant A must reproduce the published backtest"
rf, _ = cm.load_rf(idx)
base = runs[base_key][0]
universe = stocks.loc[idx].mean(axis=1)
picks = {k: sel.loc[idx] for k, (_, _, sel) in runs.items()}

rows = {}
for k, (r, t, _) in runs.items():
    r = r.loc[idx]
    st = cm.stats(r, rf)
    full = picks[base_key].sum(axis=1) == cm.TOP_N
    overlap = (picks[k] & picks[base_key]).sum(axis=1)[full].mean()
    rows[k] = {
        "Return/yr": st["annualized return"], "Sharpe": st["Sharpe"], "Sortino": st["Sortino"],
        "Max DD": st["max drawdown"], "Turnover": t.mean(),
        "Sharpe 10-17": cm.sharpe(r.loc[:"2017"], rf), "Sharpe 18-26": cm.sharpe(r.loc["2018":], rf),
        "t vs A": paired_t(r, base.loc[idx])[0], "t vs univ.": paired_t(r, universe)[0],
        "Shared with A": overlap, "No result": int(r.isna().sum()),
    }
for name, s in [("Universe, equal-weighted", universe), ("ACWX", bmk.loc[idx])]:
    st = cm.stats(s, rf)
    rows[name] = {"Return/yr": st["annualized return"], "Sharpe": st["Sharpe"], "Sortino": st["Sortino"],
                  "Max DD": st["max drawdown"],
                  "Sharpe 10-17": cm.sharpe(s.loc[:"2017"], rf), "Sharpe 18-26": cm.sharpe(s.loc["2018":], rf)}

t = pd.DataFrame(rows).T
pct = {"Return/yr", "Max DD", "Turnover"}
out = t.copy().astype(object)
for c in t.columns:
    fmt = "{:+.1f}%" if c in pct else ("{:.1f}" if c == "Shared with A" else ("{:.0f}" if c == "No result" else "{:.2f}"))
    out[c] = t[c].map(lambda x: "" if pd.isna(x) else fmt.format(x * 100 if c in pct else x))
print("Period:", idx[0].date(), "to", idx[-1].date(), "|", len(idx), "months | net of", cm.COST_BPS, "bp/side")
print(out.to_string())

stopped = stopped_as_loss(stocks).eq(-1.0) & runs[base_key][2]
hits = [(d.date(), c) for d, row in stopped.loc[idx].iterrows() for c in row.index[row]]
print("\nSeries that stop trading:", ", ".join("{} after {}".format(c, stocks[c].last_valid_index().date())
                                                for c in stocks if stocks[c].last_valid_index() < stocks.index[-1]))
print("Held when they stopped:", hits or "none")
print("'No result': months without a return, because a held name had no price (withheld) or no security had")
print("enough observations for a list. Every variant misses April 2010, the first month after the warm-up.")

os.makedirs(os.path.join("cache", "experiment"), exist_ok=True)
path = os.path.join("cache", "experiment", "capture_variants_returns.csv")
pd.DataFrame({k: r.loc[idx] for k, (r, _, _) in runs.items()}).to_csv(path)
print("Monthly returns written to", path)
