# -*- coding: utf-8 -*-
"""
Shadow list: an alternative ranking recorded every month next to the published list, but not
published as a list. It exists to test the alternative out of sample before any change to the
method (documentation/EXPERIMENTS.md, "Markov regime blend").

The alternative replaces the hard switch between up and down capture with a blend weighted by
the probability that the market rises next month, given this month's direction (a two-state
Markov chain estimated from the transitions seen so far):

    score = p * up-capture rank + (1 - p) * down-capture rank      (percentiles, lower is better)

    python shadow.py            # shadow track record against the published lists

publish.py appends the shadow picks to track/shadow_markov.csv in the same run that publishes
the official list; like track/picks.csv, the file is append-only (tools/check_append_only.py).
"""

import os

import numpy as np
import pandas as pd

import capture_model as cm
from fetch_data import SYMBOLS

PATH = os.path.join("track", "shadow_markov.csv")
COLUMNS = ["as_of", "rank", "column", "symbol", "p_up"]


def transition_probabilities(bmk):
    """P(up next | up now) and P(up next | down now), each estimated with data up to that month.
    A Laplace prior (one up and one down transition from each state) keeps early months near 0.5."""
    up = bmk > 0
    prev = up.shift(1)
    seen = prev.notna()
    from_up, from_down = seen & (prev == True), seen & (prev == False)  # noqa: E712
    p_uu = (from_up & up).cumsum().add(1) / from_up.cumsum().add(2)
    p_du = (from_down & up).cumsum().add(1) / from_down.cumsum().add(2)
    return p_uu, p_du


def markov_p(bmk):
    """Probability that next month rises, given this month's direction."""
    p_uu, p_du = transition_probabilities(bmk)
    return p_uu.where(bmk > 0, p_du)


def blend_rank(res, p):
    """Rank (1 = best) by p * up-rank + (1 - p) * down-rank, among names trading that month."""
    available = res["stocks"].notna()
    r_up = res["up_capture"].where(available).rank(axis=1, ascending=False, pct=True)
    r_down = res["down_capture"].where(available).rank(axis=1, ascending=True, pct=True)
    return (r_up.mul(p, axis=0) + r_down.mul(1 - p, axis=0)).rank(axis=1, method="first")


def markov_rank(res):
    return blend_rank(res, markov_p(res["bmk"]))


def record(res, as_of):
    """Append the shadow picks for `as_of` once; never rewrites a recorded month. Returns the picks."""
    rank = markov_rank(res)
    picks = cm.top_picks(rank.loc[:as_of])
    p = float(markov_p(res["bmk"]).loc[as_of])
    log = pd.read_csv(PATH, parse_dates=["as_of"]) if os.path.exists(PATH) else pd.DataFrame(columns=COLUMNS)
    if not (log["as_of"] == as_of).any():
        new = pd.DataFrame({"as_of": as_of, "rank": range(1, len(picks) + 1), "column": picks,
                            "symbol": [SYMBOLS.get(c, c) for c in picks], "p_up": round(p, 4)})
        log = pd.concat([log, new], ignore_index=True)
        log.assign(as_of=pd.to_datetime(log["as_of"]).dt.date).to_csv(PATH, index=False)
    return {"as_of": str(pd.Timestamp(as_of).date()), "p_up": round(p, 4), "picks": [SYMBOLS.get(c, c) for c in picks]}


def track_record(log_path, stocks):
    """Equal-weighted return of each recorded list in the following month."""
    if not os.path.exists(log_path):
        return pd.Series(dtype=float)
    log = pd.read_csv(log_path, parse_dates=["as_of"])
    out = {}
    for as_of, g in log.groupby("as_of"):
        nxt = stocks.index[stocks.index.to_period("M") == as_of.to_period("M") + 1]
        if len(nxt):
            out[nxt[0]] = stocks.loc[nxt[0], list(g["column"])].mean()
    return pd.Series(out, dtype=float).sort_index()


def main():
    res = cm.backtest(cm.load_prices(av=True))
    official = track_record(os.path.join("track", "picks.csv"), res["stocks"])
    shadow = track_record(PATH, res["stocks"])
    both = pd.DataFrame({"published": official, "shadow (Markov)": shadow}).dropna()
    if both.empty:
        print("No closed month with both lists yet.")
        return
    print((both * 100).round(2).to_string())
    growth = (1 + both).prod() - 1
    print("\nCumulative over {} months: published {:+.1%}, shadow {:+.1%}".format(len(both), *growth))
    if len(both) >= 12:
        rf, _ = cm.load_rf(both.index)
        print("Sharpe: published {:.2f}, shadow {:.2f}".format(cm.sharpe(both.iloc[:, 0], rf), cm.sharpe(both.iloc[:, 1], rf)))


if __name__ == "__main__":
    main()
