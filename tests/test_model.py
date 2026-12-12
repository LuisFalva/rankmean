# -*- coding: utf-8 -*-
"""Model tests: no look-ahead, hand-computed ranking, selection, and stocks that stop trading."""
import numpy as np
import pandas as pd
import pytest

from capture_model import backtest, stats, top_picks
from conftest import synthetic_prices


@pytest.mark.parametrize("cut", [40, 70, 100])
def test_no_lookahead(prices, cut):
    """Altering prices from a given date changes nothing computed before that date."""
    base = backtest(prices)
    altered = prices.copy()
    rng = np.random.default_rng(1)
    altered.iloc[cut:] *= rng.uniform(0.5, 1.5, size=altered.iloc[cut:].shape)
    alt = backtest(altered)
    before = prices.index[cut]
    pd.testing.assert_frame_equal(base["rank_now"].loc[:before - pd.Timedelta(days=1)], alt["rank_now"].loc[:before - pd.Timedelta(days=1)])
    pd.testing.assert_series_equal(base["port"].loc[:before - pd.Timedelta(days=1)], alt["port"].loc[:before - pd.Timedelta(days=1)])
    pd.testing.assert_series_equal(base["port_mv"].loc[:before - pd.Timedelta(days=1)], alt["port_mv"].loc[:before - pd.Timedelta(days=1)])


def hand_prices():
    """Benchmark alternates +10% / -10%. A moves twice as much; B half as much; C matches the market."""
    bmk = np.array([0.10, -0.10] * 4)
    rets = pd.DataFrame({"BMK": bmk, "A": 2 * bmk, "B": 0.5 * bmk, "C": bmk},
                        index=pd.date_range("2020-01-31", periods=8, freq="ME"))
    first = pd.DataFrame({c: [100.0] for c in rets}, index=[pd.Timestamp("2019-12-31")])
    return pd.concat([first, 100 * (1 + rets).cumprod()])


def test_capture_ranking_by_hand():
    res = backtest(hand_prices(), top_n=1, est_window=0, min_regime_observations=1)
    r = res["rank_now"]
    up_month, down_month = r.index[2], r.index[3]
    # After a rising month up capture rules (higher is better): A (2.0) > C (1.0) > B (0.5).
    assert list(r.loc[up_month].sort_values().index) == ["A", "C", "B"]
    # After a falling month down capture rules (lower is better): B (0.5) < C (1.0) < A (2.0).
    assert list(r.loc[down_month].sort_values().index) == ["B", "C", "A"]


def test_capture_ranking_waits_for_minimum_regime_observations():
    res = backtest(hand_prices(), top_n=1, est_window=0, min_regime_observations=2)

    assert res["rank_now"].iloc[0].isna().all()
    assert res["up_observations"].iloc[2].eq(2).all()
    assert res["down_observations"].iloc[2].eq(1).all()
    assert res["rank_now"].iloc[2].isna().all()
    assert res["down_observations"].iloc[3].eq(2).all()
    assert res["rank_now"].iloc[3].notna().all()


def test_publication_requires_ten_eligible_names():
    import publish

    rank = pd.DataFrame([range(1, 10)], columns=["S{}".format(i) for i in range(9)])
    with pytest.raises(SystemExit, match="only 9 of 10"):
        publish.publication_picks(rank)
    assert len(publish.publication_picks(pd.DataFrame([range(1, 11)]))) == 10


def test_publication_gate_blocks_missing_coverage_outside_the_picks(tmp_path, monkeypatch):
    import capture_model
    import crosscheck
    import publish

    path = tmp_path / "prices.csv"
    pd.DataFrame({"ACWX": [100.0, 101.0], "PICK": [50.0, 51.0], "OTHER": [20.0, 21.0]},
                 index=pd.date_range("2026-11-30", periods=2, freq="BME")).to_csv(path)
    monkeypatch.setattr(capture_model, "PRICES", str(path))
    comparison = pd.DataFrame([{"symbol": "OTHER", "months": 0, "status": "missing"}])
    monkeypatch.setattr(crosscheck, "compare", lambda _primary: comparison)
    monkeypatch.setattr(crosscheck, "verify_list", lambda *_args: [])
    res = {"bmk": pd.Series([0.01], index=[pd.Timestamp("2026-12-31")], name="ACWX")}

    problems = publish.cross_check_gate(res, ["PICK"], pd.Timestamp("2026-12-31"))

    assert problems == ["OTHER: no secondary-vendor history"]


def test_flat_or_missing_benchmark_has_no_regime():
    from capture_model import market_regime

    assert market_regime(0.0) is None
    assert market_regime(float("nan")) is None
    assert market_regime(0.01) == "up"
    assert market_regime(-0.01) == "down"


def test_zero_benchmark_month_has_no_ranking_and_keeps_previous_holdings():
    prices = hand_prices()
    prices.iloc[3, 0] = prices.iloc[2, 0]
    res = backtest(prices, top_n=1, est_window=0, min_regime_observations=1)

    flat_month = prices.index[3]
    next_month = prices.index[4]
    previous_signal_month = prices.index[2]
    assert res["rank_now"].loc[flat_month].isna().all()

    picks = list(res["rank_now"].loc[previous_signal_month].dropna().sort_values().index[:1])
    expected = res["stocks"].loc[next_month, picks].mean()
    assert res["port"].loc[next_month] == pytest.approx(expected)


def test_missing_benchmark_month_has_no_ranking():
    prices = hand_prices()
    prices.iloc[3, 0] = np.nan
    res = backtest(prices, top_n=1, est_window=0, min_regime_observations=1)

    assert res["rank_now"].loc[prices.index[3]].isna().all()


def test_portfolio_holds_previous_month_picks(prices):
    res = backtest(prices, top_n=5, est_window=0, min_regime_observations=1)
    stocks, r = res["stocks"], res["rank_now"]
    for t_prev, t in list(zip(stocks.index[:-1], stocks.index[1:]))[10:20]:
        picks = list(r.loc[t_prev].dropna().sort_values().index[:5])
        assert res["port"].loc[t] == pytest.approx(stocks.loc[t, picks].mean())


def test_missing_held_return_makes_backtest_portfolio_incomplete():
    prices = synthetic_prices(n_months=80, n_stocks=10, seed=12)
    base = backtest(prices, top_n=3, est_window=0)
    held = base["rank_now"].loc[prices.index[49]].dropna().sort_values().index[0]
    prices.loc[prices.index[50], held] = np.nan

    res = backtest(prices, top_n=3, est_window=0)

    assert res["stocks"].loc[prices.index[50], held] != res["stocks"].loc[prices.index[50], held]
    assert np.isnan(res["port"].loc[prices.index[50]])
    assert np.isnan(res["port_mv"].loc[prices.index[50]])


def test_delisted_stock_is_not_selected():
    """A stock without a price is no longer eligible: its stale median cannot put it on the list."""
    p = synthetic_prices(n_months=60, n_stocks=6, seed=3)
    # S00 is the best at everything: it rises 3x the market and barely falls... and stops trading in month 40.
    bm = p["BMK"].pct_change().fillna(0)
    star = np.where(bm > 0, 3 * bm, 0.1 * bm)
    p["S00"] = 100 * (1 + pd.Series(star, index=p.index)).cumprod()
    p.iloc[40:, p.columns.get_loc("S00")] = np.nan
    res = backtest(p, top_n=2, est_window=0)
    after = res["rank_now"].index[res["rank_now"].index >= p.index[40]]
    assert res["rank_now"].loc[after, "S00"].isna().all()
    assert "S00" in top_picks(res["rank_now"].loc[:p.index[39]], 2)


def test_stats_known_values():
    r = pd.Series([0.10, -0.05] * 6)  # 12 months
    s = stats(r)
    growth = (1.10 * 0.95) ** 6
    assert s["cumulative return"] == pytest.approx(growth - 1)
    assert s["annualized return"] == pytest.approx(growth - 1)  # 12 months = 1 year
    assert s["annualized volatility"] == pytest.approx(r.std() * np.sqrt(12))
    assert s["max drawdown"] == pytest.approx(-0.05)


def test_net_of_costs_charges_turnover(prices):
    """Net return = gross return minus 2 sides x turnover x cost; a held name costs nothing."""
    res = backtest(prices, top_n=5, est_window=0, cost_bps=10)
    gross, net, turnover = res["port"], res["port_net"], res["turnover"]
    assert turnover.iloc[0] == 1.0
    assert ((turnover >= 0) & (turnover <= 1)).all()
    assert (net - (gross - 2 * turnover * 0.001)).abs().max() < 1e-12
    assert backtest(prices, top_n=5, est_window=0, cost_bps=0)["port_net"].equals(gross)


def test_publication_window():
    """No list before the first public month, none after day 5, none for a month that is not current."""
    from datetime import date
    from publish import publication_window
    jan = pd.Period("2027-01", "M")
    assert publication_window(jan, date(2027, 1, 1)) is None
    assert publication_window(jan, date(2027, 1, 5)) is None
    assert "Too late" in publication_window(jan, date(2027, 1, 6))
    assert "starts with" in publication_window(pd.Period("2026-12", "M"), date(2026, 12, 2))
    assert publication_window(jan, date(2027, 2, 1)) is not None


def test_link_tickers():
    """Ticker cells link to their quote page; other cells are left alone."""
    from build_site import link_tickers
    out = link_tickers("<td>TSM</td><td>Taiwan</td><td>ZZZZ</td>")
    assert 'href="https://finance.yahoo.com/quote/TSM"' in out and 'rel="noopener noreferrer"' in out
    assert "<td>Taiwan</td>" in out and "<td>ZZZZ</td>" in out


def test_verify_list_blocks_unconfirmed_or_different_months():
    """The latest month of the benchmark and each list member must be confirmed by the second vendor."""
    import crosscheck
    idx = pd.date_range("2024-01-31", periods=4, freq="BME")
    primary = pd.DataFrame({"A": [100, 101, 102, 103.0], "B": [50, 51, 52, 53.0]}, index=idx)
    same = lambda sym: primary[sym].pct_change(fill_method=None)
    assert crosscheck.verify_list(primary, ["A", "B"], idx[-1], same) == []

    stale = lambda sym: same(sym).iloc[:-1]  # second vendor has not reached the last month
    assert all("not yet confirmed" in p for p in crosscheck.verify_list(primary, ["A", "B"], idx[-1], stale))
    assert len(crosscheck.verify_list(primary, ["A"], idx[-1], lambda sym: None)) == 1

    off = lambda sym: same(sym).where(same(sym).index != idx[-1], same(sym).iloc[-1] + 0.02)  # 2 pp apart
    problems = crosscheck.verify_list(primary, ["A", "B"], idx[-1], off)
    assert len(problems) == 2 and "differs by 2.00 pp" in problems[0]


@pytest.mark.parametrize("cut", [40, 70, 100])
def test_shadow_markov_no_lookahead(prices, cut):
    """The shadow ranking and its probabilities before a date do not change when later prices change."""
    import shadow
    altered = prices.copy()
    rng = np.random.default_rng(2)
    altered.iloc[cut:] *= rng.uniform(0.5, 1.5, size=altered.iloc[cut:].shape)
    a, b = backtest(prices), backtest(altered)
    before = prices.index[cut] - pd.Timedelta(days=1)
    pd.testing.assert_series_equal(shadow.markov_p(a["bmk"]).loc[:before], shadow.markov_p(b["bmk"]).loc[:before])
    pd.testing.assert_frame_equal(shadow.markov_rank(a).loc[:before], shadow.markov_rank(b).loc[:before])


def test_shadow_transition_probabilities_by_hand():
    """Up, up, down, up: from up 1 of 2 rises, from down 1 of 1, with a one-and-one Laplace prior."""
    import shadow
    bmk = pd.Series([0.01, 0.02, -0.01, 0.03], index=pd.date_range("2020-01-31", periods=4, freq="ME"))
    p_uu, p_du = shadow.transition_probabilities(bmk)
    assert p_uu.iloc[-1] == pytest.approx((1 + 1) / (2 + 2))
    assert p_du.iloc[-1] == pytest.approx((1 + 1) / (1 + 2))


def test_shadow_record_is_append_only(prices, tmp_path, monkeypatch):
    """Recording the same month twice keeps the first rows; a new month is appended."""
    import shadow
    monkeypatch.setattr(shadow, "PATH", str(tmp_path / "shadow.csv"))
    res = backtest(prices)
    first = shadow.record(res, res["rank_now"].index[-2])
    rows = open(shadow.PATH).read()
    shadow.record(res, res["rank_now"].index[-2])
    assert open(shadow.PATH).read() == rows
    shadow.record(res, res["rank_now"].index[-1])
    log = pd.read_csv(shadow.PATH)
    assert len(log) == 20 and list(log["symbol"].iloc[:10]) == first["picks"]


def test_check_published_alarm():
    """Days 3-7 of a public month without its list raise the alarm, with the reason; otherwise silence."""
    import sys
    from datetime import date
    sys.path.insert(0, "tools")
    from check_published import alarm
    assert alarm(date(2027, 1, 2), published=False) is None           # too early
    assert alarm(date(2027, 1, 3), published=True) is None            # published
    assert alarm(date(2026, 12, 3), published=False) is None          # before the public record
    assert alarm(date(2027, 1, 8), published=False) is None           # after the publication week
    msg = alarm(date(2027, 1, 3), published=False,
                reason="Not published: GLD: 2026-12 not yet confirmed\n" + "findfont: Font family 'Arial' not found.\n" * 20)
    assert "findfont" not in msg
    assert "can still be published until day 5" in msg and "GLD" in msg
    assert "skipped" in alarm(date(2027, 1, 6), published=False)


def test_available_fonts_keeps_order_and_falls_back():
    """Only installed fonts are passed to matplotlib, in the stack's order; DejaVu Sans as the last resort."""
    import brand
    fonts = brand.available_fonts()
    assert fonts and all(f in brand.SERIF for f in fonts)
    assert fonts == [f for f in brand.SERIF if f in fonts]
    assert brand.available_fonts(["No Such Font"]) == ["DejaVu Sans"]


def test_frontier_svg_uses_theme_variables(tmp_path):
    """The site's frontier chart takes every color from the page's CSS variables, with no fixed size."""
    import re
    import frontier
    pt = lambda v, r: {"vol": v, "ret": r}
    curve = [pt(0.12, 0.08), pt(0.14, 0.12), pt(0.18, 0.15)]
    d = {"curve": curve, "universe_curve": [pt(0.11, 0.09), pt(0.2, 0.3)], "universe_size": 20,
         "symbols": ["AAA", "BBB"], "vol": [0.2, 0.3], "mu": [0.1, 0.05],
         "equal": pt(0.15, 0.08), "min_var": curve[0], "max_sharpe": curve[1], "market": pt(0.16, 0.07)}
    path = tmp_path / "f.svg"
    frontier.render_svg(d, str(path))
    svg = path.read_text()
    assert svg.startswith("<svg") and 'class="chart"' in svg and "viewBox" in svg
    assert not re.search(r'<svg[^>]* width="', svg)
    assert not any(h in svg for h in frontier.SVG_THEME)
    assert "var(--fg)" in svg and "var(--list)" in svg


def test_style_tables_matches_frontier_format():
    """Tables get the frontier page's format; a name equal to its ticker is not linked twice."""
    from build_site import link_tickers, style_tables
    html = style_tables(link_tickers('<table><tr><td style="text-align: right;">1</td><td>GSK</td><td>GSK</td></tr></table>'))
    assert '<table class="data">' in html and '<td class="r">1</td>' in html
    assert html.count('class="ticker"') == 1 and '<td class="name">GSK</td>' in html


def report_fixture():
    pt = lambda v, r: {"vol": v, "ret": r}
    curve = [pt(0.12, 0.08), pt(0.14, 0.12), pt(0.18, 0.15)]
    f = {"curve": curve, "universe_curve": [pt(0.11, 0.09), pt(0.2, 0.3)], "universe_size": 20,
         "symbols": ["AAA", "BBB"], "vol": [0.2, 0.3], "mu": [0.1, 0.05], "equal": pt(0.15, 0.08),
         "min_var": curve[0], "max_sharpe": curve[1], "market": pt(0.16, 0.07), "rf": 0.03, "has_rf": True,
         "months": 60, "as_of": "2026-11-30"}
    man = {"list": "2027-01", "as_of": "2026-12-31", "generated_at": "2027-01-02T03:04:05+00:00",
           "code": {"commit": "abc123"}, "universe": {"eligible": 57},
           "parameters": {"top_n": 10, "minimum_regime_observations": 12,
                          "estimation_window_months": 24, "frontier_window_months": 60},
           "signal": {"regime": "up", "benchmark_return_in_as_of_month": 0.012},
           "data": {"first_month": "2008-04-30", "last_month": "2026-12-31", "prices_sha256": "f" * 64,
                    "risk_free_rate": "FRED TB3MS", "cross_check": {"series_compared": 60, "series_without_secondary_data": 0,
                    "series_insufficient_history": 0,
                    "series_flagged": [], "lowest_correlation": 1.0, "largest_typical_gap_pp": 0.0}},
           "picks": [{"rank": i, "symbol": "S{}".format(i), "name": "Name {}".format(i), "up_capture": 1.1, "down_capture": 0.4}
                     for i in range(1, 11)]}
    return man, f


def test_report_html_is_complete():
    """The report holds the list, Figure 1, the provenance, the sources and the numbered references."""
    import report
    man, f = report_fixture()
    page = report.build_html(man, pd.DataFrame(), f, 59)
    for needed in ["The January 2027 list", "Figure 1.", "Data and reproducibility", "Sources", "References",
                   "Markowitz", "f" * 64, "Up capture", "<svg", "Page \" counter(page)"]:
        assert needed in page, needed
    assert page.count('<td class="tick">') == 10


def test_report_pdf_fits_two_pages(tmp_path):
    """Printed by headless Chrome, the report never exceeds two pages, even with a year of history."""
    import report
    if not report.chrome():
        pytest.skip("Chrome not available")
    man, f = report_fixture()
    entries = pd.date_range("2026-01-02", periods=14, freq="BMS")
    hist = pd.DataFrame({"period": pd.period_range("2026-01", periods=14, freq="M"), "entry": entries,
                         "exit": entries + pd.offsets.BMonthBegin(1), "final": [True] * 13 + [False],
                         "model": 0.01, "universe": 0.002, "acwi": 0.004, "benchmark": -0.005})
    n = report.render_pdf(man, hist, f, 59, str(tmp_path / "r.pdf"))
    assert 1 <= n <= report.MAX_PAGES


def test_follower_record_windows_and_returns(monkeypatch):
    """Each list is bought at the first close after publication and sold at the first close after the next."""
    import track
    from fetch_data import SYMBOLS
    cols = list(SYMBOLS)[:4] + ["ACWI"]   # ACWX, three names, ACWI
    monkeypatch.setattr(track, "SYMBOLS", {c: c for c in cols[:4]})
    days = pd.bdate_range("2027-01-01", "2027-02-26")
    daily = pd.DataFrame({c: 100 * (1 + 0.001 * (i + 1)) ** np.arange(len(days)) for i, c in enumerate(cols)}, index=days)
    a, b, c = cols[1], cols[2], cols[3]
    log = pd.DataFrame({"as_of": pd.to_datetime(["2026-12-31", "2026-12-31", "2027-01-29", "2027-01-29"]),
                        "rank": [1, 2, 1, 2], "column": [a, b, b, c], "symbol": ["A", "B", "B", "C"],
                        "published_at": ["2027-01-04T02:30:00+00:00"] * 2 + ["2027-02-02T22:15:00+00:00"] * 2})
    rec = track.record(log, daily)
    assert len(rec) == 1                                  # the second list is still open
    r = rec.iloc[0]
    assert r["entry"] == pd.Timestamp("2027-01-04")       # published before the close: that day's close
    assert r["exit"] == pd.Timestamp("2027-02-03")        # next list after the close: the following day
    assert r["final"]
    ret = lambda col: daily.loc[r["exit"], col] / daily.loc[r["entry"], col] - 1
    assert r["model"] == pytest.approx((ret(a) + ret(b)) / 2)
    assert r["universe"] == pytest.approx((ret(a) + ret(b) + ret(c)) / 3)
    assert r["benchmark"] == pytest.approx(ret(cols[0])) and r["acwi"] == pytest.approx(ret("ACWI"))

    daily.loc[r["exit"], a] = np.nan
    incomplete = track.record(log, daily).iloc[0]
    assert np.isnan(incomplete["model"])
    assert np.isnan(incomplete["universe"])


def test_incomplete_record_is_explicit_in_the_site():
    import build_site

    rec = pd.DataFrame([{"period": pd.Period("2027-01"), "entry": pd.Timestamp("2027-01-04"),
                         "exit": pd.Timestamp("2027-02-03"), "final": True, "model": np.nan,
                         "universe": 0.01, "acwi": 0.02, "benchmark": 0.03, "rf": 0.0}])

    html = build_site.record_section(rec, months=True)

    assert "‡" in html and "Incomplete" in html and "withheld" in html and "—" in html


def test_follower_record_is_provisional_until_the_next_close():
    """When the next list's entry close is not in the data yet, the window ends at the latest close, provisionally."""
    import track
    from fetch_data import SYMBOLS
    cols = list(SYMBOLS)[:3]
    days = pd.bdate_range("2027-01-01", "2027-02-01")
    daily = pd.DataFrame({c: np.linspace(100, 110, len(days)) for c in cols}, index=days)
    log = pd.DataFrame({"as_of": pd.to_datetime(["2026-12-31", "2027-01-29"]), "rank": [1, 1], "column": cols[1:3],
                        "symbol": ["A", "B"], "published_at": ["2027-01-04T02:30:00+00:00", "2027-02-02T02:30:00+00:00"]})
    rec = track.record(log, daily)
    assert len(rec) == 1 and not rec.iloc[0]["final"] and rec.iloc[0]["exit"] == days[-1]


def test_significance_measures():
    """Paired t on a known difference; the deflated Sharpe falls as more variants are tried."""
    import significance as sg
    rng = np.random.default_rng(3)
    a = pd.Series(rng.normal(0.01, 0.04, 240))
    t, gap = sg.paired_t(a + 0.002, a)
    assert np.isinf(t) or np.isnan(t) or t > 100           # a constant difference is infinitely significant
    b = pd.Series(rng.normal(0.0, 0.04, 240))
    t, gap = sg.paired_t(a, b)
    assert gap == pytest.approx((a - b).mean() * 12)
    assert sg.sharpe_se(0.0, 120) == pytest.approx(np.sqrt(1 / 10))
    assert sg.deflated_sharpe(a, 1) > sg.deflated_sharpe(a, 10) > sg.deflated_sharpe(a, 100)


def test_frontier_page_table_is_in_the_html():
    """The per-stock numbers are written into the page, so they can be audited without JavaScript."""
    import frontier_viz
    pt = lambda v, r: {"vol": v, "ret": r, "w": [0.5, 0.5]}
    d = {"symbols": ["AAA", "BBB"], "mu": [0.1, 0.05], "vol": [0.2, 0.3], "sortino": [0.7, 0.2], "rf": 0.03,
         "curve": [pt(0.15, 0.07), pt(0.18, 0.09)]}
    html = frontier_viz.static_table(d, {"AAA": "Alpha"})
    assert html.count('<td class="tick">') == 2 and "Alpha" in html and "Sortino" in html
