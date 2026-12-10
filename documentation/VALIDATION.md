# Validation

## Automated tests (`tests/`)

Run with `python -m pytest tests`. They use synthetic data, so they need no API key, and they run on every push.

| Test | What it proves |
|---|---|
| `test_no_lookahead` | Altering every price after a date changes no ranking or return computed before it. |
| `test_capture_ranking_by_hand` | Rankings match a case computed by hand, in both regimes. |
| `test_portfolio_holds_previous_month_picks` | Each month's return comes from the list chosen the month before. |
| `test_delisted_stock_is_not_selected` | A stock that stops trading cannot re-enter the list on a stale median. |
| `test_net_of_costs_charges_turnover` | Net returns subtract exactly 2 × turnover × cost. |
| `test_stats_known_values` | Statistics match hand-computed values. |
| `test_metrics_match_empyrical` | Return, volatility, drawdown, Sharpe and Sortino match the independent `empyrical` library to 1e-9. |
| `test_min_variance_matches_cvxpy`, `test_frontier_points_match_cvxpy` | Frontier portfolios match the independent `cvxpy` solver. |
| `test_max_sharpe_close_to_cvxpy` | The grid's maximum Sharpe is within 1% of the exact tangency portfolio. |

## Data validation (`validate_data.py`)

Compares Alpha Vantage against Bloomberg month by month over 2008-2020. Results for the series checked so far:

- **U.S.-listed stocks and ADRs:** correlation 1.00 and a typical gap of 0.00 percentage points in months without dividends.
- **Benchmark (ACWX against the MXWDU index):** correlation 0.99; the gap is the ETF's dividend yield and fees.
- **Over-the-counter ADRs standing in for foreign listings:** correlation 0.51 to 0.93. These were removed (see [DATA.md](DATA.md)).

## Issues found and fixed

| Issue | Effect | Fix |
|---|---|---|
| A stock that stopped trading kept its last median and stayed eligible. | It could top the ranking for years after delisting. | Only stocks that traded that month are ranked (`backtest`). |
| Over-the-counter ADRs did not match the original series. | Two of them were on the current list. | Removed from the universe. |
| Rendering: signs disappeared in one typeface; a hyphen was replaced by a minus sign. | Wrong-looking figures in images and text. | Fixed in `publish.py`. |
