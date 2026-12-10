# rankmean

A monthly list of the stocks and ETFs that have behaved best against the global market, with a public, timestamped track record.

**Site:** https://luisfalva.github.io/rankmean/

Each stock is measured by its *up capture* (how much it rises when the market rises) and its *down capture* (how much it falls when the market falls) against the iShares MSCI ACWI ex U.S. ETF (ACWX). After a rising month the universe is ranked by up capture; after a falling month, by down capture. The top 10 are held, equal-weighted, through the following month.

## Quick start

```bash
pip install pandas numpy scipy openpyxl matplotlib markdown
python model1.py          # backtest on the original data in data.xlsx (2007-2020)
python fetch_data.py      # Alpha Vantage adjusted prices (needs ALPHAVANTAGE_API_KEY)
python model1.py --av     # backtest up to the latest month-end
```

The free Alpha Vantage plan allows 25 requests a day. `fetch_data.py` caches every series in `cache/` and, when run again, only requests what is missing. Alpha Vantage data is never committed (see `.gitignore`).

## The model (`model1.py`)

- **Capture:** expanding median of (stock return / benchmark return) over rising or falling months, using past data only.
- **Signal:** at the close of month t-1 the universe is ranked by up capture if t-1 rose, or by down capture if it fell. The portfolio is held through month t, so no future information is used.
- **Eligibility:** only stocks that traded that month can enter the list.
- **Reported against:** the benchmark and the whole universe at equal weights, which separates the value of the ranking from the value of the universe.
- **Net of costs:** the backtest also reports returns after transaction costs (10 bp per side by default), charged on the share of the portfolio replaced each month.
- **Minimum-variance variant:** the same 10 names weighted for minimum variance (36-month covariance, long only, 25% cap per position).

## Data

- The benchmark MXWDU is replaced by the ACWX ETF, and the gold and palladium futures by the GLD and PALL ETFs.
- Ten non-U.S. listings were removed from the universe because their over-the-counter ADRs do not reproduce the original series (correlation of 0.51 to 0.93 against Bloomberg, while U.S.-listed names score 1.00): Keyence, Airbus, Kering, LVMH, Adidas, Nestlé, Ubisoft, Bayer, Vinci and Iberdrola. The universe has 60 stocks and ETFs.
- **Limitations:** the universe was chosen in 2020, so the backtest carries survivorship bias before that year.

## Monthly publication

```bash
python fetch_data.py --max-age-days 20   # refresh prices (about 3 days on the free plan)
python publish.py --dry-run              # print this month's list without writing anything
python publish.py                        # write track/YYYY-MM.md, the images, and append to track/picks.csv
python build_site.py                     # rebuild the public site in docs/
```

- `track/YYYY-MM.md` is the newsletter text; `track/YYYY-MM.png` (1080x1350) is the social card; `track/YYYY-MM-frontier.png` is the frontier chart.
- `track/picks.csv` is the public record: each list is appended once, with its date, and is never rewritten. The track record is computed from those published lists, not from the backtest.
- The publication only runs once prices reach the previous month's close.
- Sharpe and Sortino ratios are added once the record reaches 12 months.

## Risk: Sharpe, Sortino and the efficient frontier

- `model1.py` reports annualized Sharpe and Sortino ratios with the 3-month U.S. Treasury bill as the risk-free rate (`fetch_data.py` downloads it; without it, 0 is used). Sortino measures downside deviation over all months.
- `python frontier.py` draws the long-only efficient frontier of the current list (last 60 months) and of the whole universe, marking the equal-weighted list, minimum variance, maximum Sharpe and the global market. It is an analysis tool: the frontier depends heavily on past returns.
- `python frontier_viz.py` builds `frontier.html`, an interactive page with the portfolio cloud, both frontiers, the capital market line and a risk selector that shows the weights (3, 5 and 10-year windows). The public site serves the same page.

## Validation

```bash
pip install pytest empyrical-reloaded cvxpy
python -m pytest tests     # model, metrics (against empyrical) and frontier (against cvxpy)
python validate_data.py    # Alpha Vantage prices against Bloomberg, series by series
```

- `tests/test_model.py`: no look-ahead (altering later prices changes nothing earlier), hand-computed ranking, selection from the previous month, a stock that stops trading cannot re-enter the list, and transaction costs.
- `tests/test_metrics.py`: return, volatility, drawdown, Sharpe and Sortino match empyrical.
- `tests/test_frontier.py`: minimum variance and frontier points match cvxpy; the grid's maximum Sharpe lands within 1% of the exact optimum.

## Disclaimer

For educational purposes only. Not investment advice or an advisory service. Past performance does not guarantee future results.
