# -*- coding: utf-8 -*-
"""
Ranks stocks by up/down capture against the benchmark and backtests a monthly
portfolio of the TOP_N best, using past data only:

- A stock's capture is the expanding median of (stock return / benchmark return)
  over the benchmark's rising (up) or falling (down) months.
- At the close of month t-1 stocks are ranked with what is known up to t-1:
  by up capture (higher is better) if t-1 rose, by down capture (lower is
  better) if it fell. The TOP_N are bought and held through month t.

    python capture_model.py               # current prices (prices.csv, built by fetch_data.py)
    python capture_model.py --bloomberg   # the original 2007-2020 study data (data.xlsx, private, not distributed)
"""

import os
import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize

TOP_N = 10
EST_WINDOW = 24  # months of history before investing
MIN_REGIME_OBSERVATIONS = 12
COV_WINDOW = 36  # months used to estimate covariances (minimum-variance variant)
MAX_WEIGHT = 0.25  # per-position cap in the minimum-variance variant
COST_BPS = 10  # transaction cost per side, in basis points, for the net-of-costs series
RF_PATH = os.path.join("cache", "fred", "TB3MS.csv")
PRICES = os.environ.get("RANKMEAN_PRICES", "prices.csv")  # alternative path, for tests only
BLOOMBERG = "data.xlsx"  # original study data, private


def load_prices(av):
    if av:
        # Tiingo adjusted month-end prices up to the last closed month (built by fetch_data.py).
        monthly = pd.read_csv(PRICES, index_col=0, parse_dates=True)
    else:
        # Original Bloomberg data (2007-2020, price only, no dividends). Licensed data: kept
        # locally by the author and not distributed with the repository.
        if not os.path.exists(BLOOMBERG):
            sys.exit("{} is not distributed with the repository (licensed data).".format(BLOOMBERG))
        monthly = pd.read_excel(BLOOMBERG, "Hoja3", index_col=0)
    # The last row may be an unfinished month (e.g. 2020-01-16): drop it.
    last = monthly.index[-1]
    if (last + pd.offsets.BMonthEnd(0) - last).days > 3:
        monthly = monthly.iloc[:-1]
    # One row per month, dated at the last business day: vendors may stamp a month-end on
    # different days for different series, which would otherwise split a month in two.
    monthly = monthly.groupby(monthly.index.to_period("M")).last()
    monthly.index = pd.DatetimeIndex([pd.offsets.BMonthEnd().rollback(p.to_timestamp(how="end").normalize()) for p in monthly.index])
    # The backtest starts once the benchmark has data (ACWX trades from 2008).
    return monthly.loc[monthly.iloc[:, 0].first_valid_index():]


def load_rf(index):
    """Monthly risk-free rate (FRED TB3MS, 3-month U.S. Treasury bill) aligned to the index.

    Returns (series, True), or (zeros, False) when the rate has not been downloaded.
    """
    if not os.path.exists(RF_PATH) or not os.path.getsize(RF_PATH):
        return pd.Series(0.0, index=index), False
    y = pd.read_csv(RF_PATH, parse_dates=["observation_date"], index_col="observation_date")["TB3MS"]
    y = pd.to_numeric(y, errors="coerce").sort_index()  # annual yield in %
    monthly = (1 + y / 100) ** (1 / 12) - 1
    monthly.index = monthly.index.to_period("M")
    aligned = monthly.reindex(index.to_period("M")).ffill().fillna(0.0)
    return pd.Series(aligned.values, index=index), True


def market_regime(benchmark_return):
    if pd.isna(benchmark_return) or benchmark_return == 0:
        return None
    return "up" if benchmark_return > 0 else "down"


def min_variance_weights(hist, max_weight=MAX_WEIGHT):
    """Minimum-variance weights (long only, capped per position).

    Uses covariances only, never expected returns: estimating means is what makes
    the efficient frontier unstable. The covariance is shrunk halfway toward its
    diagonal so that short samples do not produce extreme weights.
    """
    cov = hist.cov().values
    cov = 0.5 * cov + 0.5 * np.diag(np.diag(cov))
    n = len(cov)
    cap = max(max_weight, 1 / n)
    res = minimize(lambda w: w @ cov @ w, np.full(n, 1 / n), method="SLSQP", bounds=[(0, cap)] * n,
                   constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1}])
    w = np.clip(res.x, 0, None) if res.success else np.full(n, 1 / n)
    return pd.Series(w / w.sum(), index=hist.columns)


def backtest(monthly, top_n=TOP_N, est_window=EST_WINDOW, cost_bps=COST_BPS,
             min_regime_observations=MIN_REGIME_OBSERVATIONS):
    # Some series start late or stop trading: their months without a price are NaN.
    returns = monthly.pct_change(fill_method=None).iloc[1:]
    bmk = returns.iloc[:, 0]
    stocks = returns.iloc[:, 1:]

    up = bmk > 0
    down = bmk < 0  # with a zero return the ratio is undefined: the month counts as neither

    ratio = stocks.div(bmk, axis=0)
    # expanding() skips NaN: each month carries the median of the up (or down) months seen so far.
    up_ratio = ratio.where(up, axis=0)
    down_ratio = ratio.where(down, axis=0)
    up_observations = up_ratio.notna().cumsum()
    down_observations = down_ratio.notna().cumsum()
    up_capt = up_ratio.expanding().median().where(up_observations >= min_regime_observations)  # higher is better
    down_capt = down_ratio.expanding().median().where(down_observations >= min_regime_observations)  # lower is better

    # Only stocks that traded this month are eligible: a stock that stopped trading
    # would otherwise keep its last median forever and could stay on the list.
    available = stocks.notna() & up_capt.notna() & down_capt.notna()
    rank_up = up_capt.where(available).rank(axis=1, ascending=False, method="first")
    rank_down = down_capt.where(available).rank(axis=1, ascending=True, method="first")
    has_regime = up | down
    rank_now = rank_up.where(up, rank_down, axis=0).where(has_regime, axis=0)

    # Ranking computed at the close of t-1 -> portfolio held through t.
    selected = rank_now.shift(1) <= top_n
    no_previous_signal = ~has_regime.shift(1, fill_value=False)
    selected = selected.where(~no_previous_signal, selected.shift(1, fill_value=False), axis=0)

    held_returns = stocks.where(selected)
    port = held_returns.mean(axis=1).where((~selected | stocks.notna()).all(axis=1) & selected.any(axis=1))
    port = port.iloc[est_window:]

    # Net of costs: each month the names that leave are sold and the new ones bought.
    # One-way turnover = share of the portfolio replaced; cost = 2 sides x turnover x cost.
    held = selected.loc[port.index]
    changed = (held & ~held.shift(1, fill_value=False)).sum(axis=1)
    size = held.sum(axis=1).replace(0, np.nan)
    turnover = (changed / size).fillna(0.0)
    turnover.iloc[0] = 1.0  # the first month buys the whole portfolio
    port_net = port - 2 * turnover * cost_bps / 10_000

    # Variant: the same top_n, weighted for minimum variance (estimated with data up to t-1 only).
    port_mv = pd.Series(index=port.index, dtype=float)
    for t in port.index:
        picks = list(selected.columns[selected.loc[t]])
        if not picks or stocks.loc[t, picks].isna().any():
            continue
        past = stocks.loc[:t].iloc[:-1].tail(COV_WINDOW)[picks]
        picks = [c for c in picks if past[c].count() >= 24]
        if len(picks) < 2:
            port_mv[t] = stocks.loc[t, picks].mean() if picks else np.nan
            continue
        w = min_variance_weights(past[picks].dropna())
        port_mv[t] = float((w * stocks.loc[t, picks]).sum())

    return {
        "up_capture": up_capt,
        "down_capture": down_capt,
        "up_observations": up_observations,
        "down_observations": down_observations,
        "port_mv": port_mv,
        "port_net": port_net,
        "turnover": turnover,
        "stocks": stocks,
        "bmk": bmk,
        "rank_now": rank_now,
        "port": port,
        "bench": bmk.loc[port.index],
        # The whole universe at equal weights: separates the value of the ranking from that of the universe.
        "universe": stocks.mean(axis=1).loc[port.index],
    }


def top_picks(rank_now, top_n=TOP_N):
    """The top_n at the last month-end (the names held the following month)."""
    return list(rank_now.iloc[-1].dropna().sort_values().index[:top_n])


def sharpe(r, rf):
    """Annualized Sharpe ratio: excess return over the risk-free rate divided by its volatility."""
    ex = r - rf.loc[r.index]
    return ex.mean() / ex.std() * np.sqrt(12)


def sortino(r, rf):
    """Annualized Sortino ratio: like Sharpe, but only penalizes volatility below the risk-free rate.

    Downside deviation uses ALL months (months above the rate count as 0).
    """
    ex = r - rf.loc[r.index]
    downside = np.sqrt((np.minimum(ex, 0) ** 2).mean())
    return ex.mean() / downside * np.sqrt(12)


def stats(r, rf=None):
    r = r.dropna()
    rf = pd.Series(0.0, index=r.index) if rf is None else rf
    growth = (1 + r).cumprod()
    years = len(r) / 12
    return pd.Series({
        "cumulative return": growth.iloc[-1] - 1,
        "annualized return": growth.iloc[-1] ** (1 / years) - 1,
        "annualized volatility": r.std() * np.sqrt(12),
        "max drawdown": (growth / growth.cummax() - 1).min(),
        "Sharpe": sharpe(r, rf),
        "Sortino": sortino(r, rf),
    })


def main():
    res = backtest(load_prices(av="--bloomberg" not in sys.argv))
    port, bench, universe = res["port"], res["bench"], res["universe"]
    rf, has_rf = load_rf(res["stocks"].index)
    summary = pd.DataFrame({
        "top {}".format(TOP_N): stats(port, rf),
        "top {} net of costs".format(TOP_N): stats(res["port_net"], rf),
        "top {} min. variance".format(TOP_N): stats(res["port_mv"], rf),
        "benchmark": stats(bench, rf),
        "universe (equal weight)": stats(universe, rf),
    })
    print("Backtest {} to {} ({} months)".format(port.index[0].date(), port.index[-1].date(), len(port)))
    print("Sharpe and Sortino {}".format("use the 3-month Treasury bill as the risk-free rate" if has_rf else
                                         "use a risk-free rate of 0 (cache/fred/TB3MS.csv is missing)"))
    print("Costs: {} bp per side; average one-way turnover {:.0%} a month".format(COST_BPS, res["turnover"].iloc[1:].mean()))
    print(summary.round(3).to_string())
    print("months the model beats the benchmark: {:.0%} / the universe: {:.0%}".format((port > bench).mean(), (port > universe).mean()))
    print("\nTop {} for next month (ranking as of {}):".format(TOP_N, res["rank_now"].index[-1].date()))
    print(", ".join(top_picks(res["rank_now"])))


if __name__ == "__main__":
    main()
