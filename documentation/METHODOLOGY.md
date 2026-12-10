# Methodology

This document specifies every calculation behind the rankmean list, in the order the code runs it. Each section names the function that implements it.

## 1. Data

- **Prices:** month-end closes adjusted for dividends and splits, from Tiingo and cross-checked against Alpha Vantage, one series per stock or ETF (`fetch_data.py`, `crosscheck.py`). Returns are simple monthly returns, r<sub>i,t</sub> = P<sub>i,t</sub> / P<sub>i,t−1</sub> − 1.
- **Benchmark:** iShares MSCI ACWI ex U.S. ETF (ACWX). Its monthly return is b<sub>t</sub>.
- **Unfinished months** are dropped: each series keeps only months that have closed (`fetch_data.monthly`), and the model ignores a last row that is not a month-end (`load_prices`).
- **Risk-free rate:** 3-month U.S. Treasury bill (FRED series TB3MS), converted from an annual rate y to a monthly rate (1 + y)<sup>1/12</sup> − 1 (`load_rf`).

## 2. Capture ratios (`backtest`)

For each stock *i* and month *t*, the ratio q<sub>i,t</sub> = r<sub>i,t</sub> / b<sub>t</sub>.

- **Up capture** U<sub>i,t</sub>: median of q<sub>i,s</sub> over all months s ≤ t with b<sub>s</sub> > 0.
- **Down capture** D<sub>i,t</sub>: median of q<sub>i,s</sub> over all months s ≤ t with b<sub>s</sub> < 0.
- Months with b<sub>s</sub> = 0 enter neither median (the ratio is undefined).

Medians, rather than means, keep a single month with a tiny benchmark move (which makes q explode) from dominating the estimate.

## 3. Ranking and selection (`backtest`, `top_picks`)

At the close of month *t*:

1. **Eligible stocks** are those with a return in month *t*. A stock that stops trading is no longer ranked, even though its medians still exist.
2. **Regime:** if b<sub>t</sub> > 0, eligible stocks are ranked by U<sub>i,t</sub>, higher first; if b<sub>t</sub> < 0, by D<sub>i,t</sub>, lower first. Ties are broken by column order.
3. **Selection:** the top N = 10 form the list for month *t* + 1.

Only information available at the close of *t* is used. `tests/test_model.py` checks this by altering every price after a date and confirming that nothing computed before that date changes.

## 4. Portfolio returns (`backtest`)

- **Gross:** equal-weighted mean of the selected stocks' returns in month *t* + 1. A stock with no return that month is left out of the mean.
- **Net of costs:** one-way turnover τ<sub>t</sub> is the share of the portfolio replaced at rebalancing (the first month counts as 1). Net return = gross − 2 · τ<sub>t</sub> · c, with c = 10 basis points per side by default.
- **Benchmark and universe:** ACWX, and the equal-weighted mean of all eligible stocks. The universe comparison isolates the value of the ranking from the value of the stocks chosen for the universe.
- The backtest starts after 24 months of history (`EST_WINDOW`).

## 5. Performance statistics (`stats`, `sharpe`, `sortino`)

With monthly returns r<sub>1</sub>…r<sub>n</sub> and excess returns e<sub>t</sub> = r<sub>t</sub> − rf<sub>t</sub>:

| Statistic | Formula |
|---|---|
| Cumulative return | ∏(1 + r<sub>t</sub>) − 1 |
| Annualized return | (∏(1 + r<sub>t</sub>))<sup>12/n</sup> − 1 |
| Annualized volatility | sample std(r) · √12 |
| Maximum drawdown | min over t of (G<sub>t</sub> / max<sub>s≤t</sub> G<sub>s</sub> − 1), with G the growth of 1 |
| Sharpe ratio | mean(e) / sample std(e) · √12 |
| Sortino ratio | mean(e) / √(mean(min(e, 0)²)) · √12 |

The Sortino downside deviation averages over **all** months, counting months above the risk-free rate as zero. `tests/test_metrics.py` checks every statistic against the independent `empyrical` library.

## 6. Published track record (`publish.py`)

- Each month's list is appended to `track/picks.csv` with its date and is never rewritten. A continuous-integration check rejects any change to an existing row.
- The track record shown on the site is computed from those published lists, never from the backtest.
- Each publication also writes `track/YYYY-MM.json`: the code commit that produced it, a SHA-256 fingerprint of the price file, the parameters, the market regime that chose the ranking, and the up and down capture of every pick.
- Sharpe and Sortino ratios of the track record are shown once it reaches 12 months.

## 7. Efficient frontier (`frontier.py`)

Estimated over the last 60 months (36 and 120 on the interactive page) for the stocks on the current list, and separately for the whole universe:

- Expected returns μ = 12 · mean of monthly returns; covariance Σ = 12 · sample covariance.
- Long-only frontier: for each target return m between the minimum-variance return and max(μ), minimize wᵀΣw subject to Σw<sub>i</sub> = 1, w ≥ 0 and wᵀμ = m (SLSQP).
- Maximum Sharpe: the frontier point with the highest (wᵀμ − rf) / √(wᵀΣw).
- `tests/test_frontier.py` checks minimum variance and frontier points against `cvxpy`, and the maximum Sharpe point against the exact tangency portfolio (within 1%).

The frontier relies on past mean returns, which are noisy estimates. It is shown to compare risk and reward, not to set weights; the published list is always equal-weighted.

## 8. Minimum-variance variant (`min_variance_weights`)

A research comparison, not the published portfolio: the same 10 stocks weighted to minimize variance over 36 months, with the covariance shrunk halfway toward its diagonal, long only and capped at 25% per position.
