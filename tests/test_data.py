# -*- coding: utf-8 -*-
"""Data handling: month-end normalization and the cross-check between vendors."""
import os

import numpy as np
import pandas as pd
import pytest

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


def test_crosscheck_blocks_missing_or_insufficient_secondary_history():
    idx = pd.date_range("2020-01-31", periods=36, freq="BME")
    rng = np.random.default_rng(7)
    prices = 100 * np.cumprod(1 + rng.normal(0.01, 0.04, len(idx)))
    primary = pd.DataFrame({"MATCH": prices, "SHORT": prices, "MISSING": prices}, index=idx)

    def secondary(sym):
        if sym == "MISSING":
            return None
        returns = primary[sym].pct_change(fill_method=None)
        return returns if sym == "MATCH" else returns.iloc[-13:]

    rep = crosscheck.compare(primary, secondary).set_index("symbol")
    assert rep.loc["MATCH", "status"] == "ok"
    assert rep.loc["SHORT", "status"] == "insufficient"
    assert rep.loc["MISSING", "status"] == "missing"

    summary = crosscheck.summary(rep.reset_index())
    assert summary["series_compared"] == 1
    assert summary["series_confirmed"] == 1
    assert summary["series_without_secondary_data"] == 1
    assert summary["series_insufficient_history"] == 1


def test_crosscheck_flags_uncalculable_correlation():
    idx = pd.date_range("2020-01-31", periods=30, freq="BME")
    primary = pd.DataFrame({"FLAT": np.full(len(idx), 100.0)}, index=idx)
    secondary = {"FLAT": pd.Series(np.zeros(len(idx)), index=idx)}

    rep = crosscheck.compare(primary, secondary_of=lambda sym: secondary[sym])

    assert rep.loc[0, "status"] == "mismatch"
    assert crosscheck.summary(rep)["series_flagged"] == ["FLAT"]


def test_load_prices_merges_month_ends_stamped_on_different_days(tmp_path, monkeypatch):
    import capture_model
    path = tmp_path / "prices.csv"
    pd.DataFrame({"BMK": [100.0, None, 101.0, 102.0], "A": [None, 50.0, 51.0, 52.0]},
                 index=pd.to_datetime(["2025-09-30", "2025-10-30", "2025-10-31", "2025-11-28"])).to_csv(path)
    monkeypatch.setattr(capture_model, "PRICES", str(path))
    p = capture_model.load_prices(av=True)
    assert list(p.index.to_period("M").astype(str)) == ["2025-09", "2025-10", "2025-11"]
    assert p.loc["2025-10"].iloc[0].tolist() == [101.0, 51.0]


def test_empty_vendor_cache_prevents_partial_price_table(tmp_path, monkeypatch):
    import fetch_data

    cache = tmp_path / "cache"
    folder = cache / fetch_data.FOLDER["tiingo"]
    folder.mkdir(parents=True)
    (folder / "A.csv").write_text("date,adj_close\n2025-01-31,100\n2025-02-28,101\n")
    (folder / "B.csv").write_text("")
    output = tmp_path / "prices.csv"
    monkeypatch.setattr(fetch_data, "CACHE", str(cache))
    monkeypatch.setattr(fetch_data, "SYMBOLS", {"A": "A", "B": "B"})
    monkeypatch.setattr(fetch_data, "EXTRA", {})
    monkeypatch.setattr(fetch_data, "OUT", {"tiingo": str(output), "alphavantage": str(tmp_path / "av.csv")})
    monkeypatch.setattr(fetch_data, "DAILY_OUT", str(tmp_path / "daily.csv"))
    monkeypatch.setattr(fetch_data, "BENCH_OUT", str(tmp_path / "bench.csv"))

    with pytest.raises(SystemExit):
        fetch_data.build_table("tiingo", None)

    assert not output.exists()
    assert not (tmp_path / "daily.csv").exists()


def test_tiingo_burst_waits_for_the_allowance_and_completes(tmp_path, monkeypatch):
    """When the hourly allowance runs out, the download waits and resumes without skipping a series."""
    import fetch_data
    symbols = {"S{}".format(i): "T{}".format(i) for i in range(5)}
    calls, waits = [], []
    csv = "date,adj_close\n2024-01-31,1\n2024-02-29,2\n"

    def fake_fetch(sym, key):
        calls.append(sym)
        if len(calls) == 3:  # the allowance runs out on the third request
            raise fetch_data.RateLimited("hourly limit")
        return csv

    monkeypatch.setattr(fetch_data, "SYMBOLS", symbols)
    monkeypatch.setattr(fetch_data, "CACHE", str(tmp_path))
    monkeypatch.setattr(fetch_data, "OUT", {"tiingo": str(tmp_path / "prices.csv"), "alphavantage": str(tmp_path / "av.csv")})
    monkeypatch.setattr(fetch_data, "EXTRA", {})
    monkeypatch.setattr(fetch_data, "DAILY_OUT", str(tmp_path / "daily.csv"))
    monkeypatch.setattr(fetch_data, "BENCH_OUT", str(tmp_path / "bench.csv"))
    monkeypatch.setattr(fetch_data, "VENDORS", {"tiingo": (fake_fetch, "X", "x")})
    monkeypatch.setattr(fetch_data, "api_key", lambda env, svc: "key")
    monkeypatch.setattr(fetch_data, "PAUSE_S", {"tiingo": 0})
    monkeypatch.setattr(fetch_data, "WAIT_ON_LIMIT_S", {"tiingo": 0})
    monkeypatch.setattr(fetch_data.time, "sleep", lambda s: waits.append(s))
    fetch_data.update_vendor("tiingo", None)
    assert sorted(os.listdir(tmp_path / fetch_data.FOLDER["tiingo"])) == sorted(s + ".csv" for s in symbols.values())
    assert calls.count("T2") == 2  # the request that hit the limit was retried after the wait
