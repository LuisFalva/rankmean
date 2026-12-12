# -*- coding: utf-8 -*-
"""
The published track record, measured as a follower could have earned it.

Each list is bought at the first U.S. close after it was published and held until the first
close after the next list was published. The same window is applied to the universe at
equal weights, to ACWX and to ACWI, so every comparison covers exactly the same days.
Returns use daily closes adjusted for dividends and splits (prices_daily.csv), before
transaction costs.

The model itself is defined month-end to month-end (capture_model.py); this module only
measures what a reader of the published lists could actually have captured.

    python track.py      # the record so far

Because a list is published before the market opens, the final day of the previous list's
window is only known one trading day later. Until then its row is provisional (final=False)
and ends at the latest close available.
"""

import os

import numpy as np
import pandas as pd

from fetch_data import BENCH_OUT, DAILY_OUT, SYMBOLS

PICKS = os.path.join("track", "picks.csv")
BENCHMARK = next(iter(SYMBOLS))  # ACWX, first column of the universe table
SECOND_BENCHMARK = "ACWI"
# A U.S. close is reachable if the list was published before 20:00 UTC that day (the close is
# 21:00 UTC in winter and 20:00 UTC in summer, so this never assumes an unreachable close).
CLOSE_CUTOFF = pd.Timedelta(hours=20)
COLUMNS = ["period", "published_at", "entry", "exit", "final", "model", "universe", "acwi", "benchmark", "rf"]


def load_daily(path=DAILY_OUT):
    return pd.read_csv(path, index_col=0, parse_dates=True) if os.path.exists(path) else None


def entry_day(published_at, days):
    """The first trading day whose close comes after the publication time (UTC)."""
    ts = pd.Timestamp(published_at)
    ts = ts.tz_convert("UTC").tz_localize(None) if ts.tzinfo else ts
    later = days[days + CLOSE_CUTOFF > ts]
    return later[0] if len(later) else None


def window_return(daily, cols, start, end):
    """Equal-weighted return of `cols` from the close of `start` to the close of `end`;
    a missing or invalid price makes the return incomplete rather than reweighting the rest."""
    if not cols or any(c not in daily.columns for c in cols):
        return np.nan
    prices = daily.loc[[start, end], cols].to_numpy(dtype=float)
    if not np.isfinite(prices).all() or (prices <= 0).any():
        return np.nan
    r = daily.loc[end, cols] / daily.loc[start, cols] - 1
    return float(r.mean())


def record(log, daily, rf_monthly=None):
    """One row per published list whose holding window has started and closed (or is closing).
    log: track/picks.csv (as_of, rank, column, symbol, published_at)."""
    if daily is None or log.empty or "published_at" not in log:
        return pd.DataFrame(columns=COLUMNS)
    days = daily.index
    pubs = log.drop_duplicates("as_of").sort_values("as_of")[["as_of", "published_at"]].reset_index(drop=True)
    universe = [c for c in SYMBOLS if c != BENCHMARK]
    rows = []
    for k, (as_of, published_at) in pubs.iterrows():
        if k + 1 >= len(pubs):
            break  # the current list: its window is still open
        start = entry_day(published_at, days)
        nxt = entry_day(pubs.loc[k + 1, "published_at"], days)
        if start is None:
            continue
        final = nxt is not None
        end = nxt if final else days[-1]
        if end <= start:
            continue
        cols = list(log.loc[log["as_of"] == as_of, "column"])
        period = pd.Timestamp(as_of).to_period("M") + 1
        rf = np.nan
        if rf_monthly is not None:
            months = rf_monthly[(rf_monthly.index.to_period("M") >= start.to_period("M")) &
                                (rf_monthly.index.to_period("M") <= end.to_period("M"))]
            rf = float(months.mean() * max((end - start).days, 1) / 30.4) if len(months) else np.nan
        rows.append({"period": period, "published_at": published_at, "entry": start, "exit": end, "final": final,
                     "model": window_return(daily, cols, start, end),
                     "universe": window_return(daily, universe, start, end),
                     "acwi": window_return(daily, [SECOND_BENCHMARK], start, end) if SECOND_BENCHMARK in daily else np.nan,
                     "benchmark": window_return(daily, [BENCHMARK], start, end), "rf": rf})
    return pd.DataFrame(rows, columns=COLUMNS)


def load_record():
    """The record from the files on disk (picks, daily prices, risk-free rate)."""
    from capture_model import load_rf
    if not os.path.exists(PICKS):
        return pd.DataFrame(columns=COLUMNS)
    log = pd.read_csv(PICKS, parse_dates=["as_of"])
    daily = load_daily()
    if daily is None:
        return pd.DataFrame(columns=COLUMNS)
    months = pd.date_range(daily.index[0], daily.index[-1] + pd.offsets.MonthEnd(1), freq="BME")
    rf, _ = load_rf(months)
    return record(log, daily, rf)


def main():
    rec = load_record()
    if rec.empty:
        print("No closed holding window yet.")
        return
    view = rec.assign(**{k: (rec[k] * 100).round(2) for k in ["model", "universe", "acwi", "benchmark"]})
    print(view[["period", "entry", "exit", "final", "model", "universe", "acwi", "benchmark"]].to_string(index=False))


if __name__ == "__main__":
    main()
