# -*- coding: utf-8 -*-
"""Data handling: month-end normalization and the cross-check between vendors."""
import numpy as np
import pandas as pd

import crosscheck
from fetch_data import monthly


def test_monthly_keeps_one_row_per_closed_month():
    today = pd.Timestamp.today().normalize()
    days = pd.bdate_range(today - pd.DateOffset(months=4), today)
    csv = pd.DataFrame({"date": days.strftime("%Y-%m-%d"), "adj_close": np.arange(len(days), dtype=float)}).to_csv(index=False)
    s = monthly(csv)
    assert s.index.to_period("M").is_unique
    assert (s.index.to_period("M") < pd.Period(today, "M")).all()  # the current month never appears
    # Each value is the month's last close, dated at the last business day of the month.
    for d, v in s.items():
        last = days[days.to_period("M") == d.to_period("M")][-1]
        assert v == float(np.where(days == last)[0][0])
        assert d == pd.offsets.BMonthEnd().rollback(d)


def test_crosscheck_flags_a_diverging_series():
    idx = pd.date_range("2018-01-31", periods=60, freq="BME")
    rng = np.random.default_rng(0)
    good = 100 * np.cumprod(1 + rng.normal(0.01, 0.05, 60))
    bad = 100 * np.cumprod(1 + rng.normal(0.01, 0.05, 60))
    primary = pd.DataFrame({"G": good, "B": good}, index=idx)
    secondary = {"G": pd.Series(good, index=idx).pct_change(), "B": pd.Series(bad, index=idx).pct_change()}
    rep = crosscheck.compare(primary, secondary_of=lambda sym: secondary[sym])
    assert rep.set_index("symbol").loc["G", "flag"] == False  # noqa: E712
    assert rep.set_index("symbol").loc["B", "flag"] == True  # noqa: E712
    s = crosscheck.summary(rep)
    assert s["series_compared"] == 2 and s["series_flagged"] == ["B"]
