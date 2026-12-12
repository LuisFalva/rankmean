# Validation

## Automated tests (`tests/`)

Run with `python -m pytest tests`. They use synthetic data, so they need no API key, and they run on every push.

| Test | What it proves |
|---|---|
| `test_no_lookahead` | Altering every price after a date changes no ranking or return computed before it. |
| `test_capture_ranking_by_hand` | Rankings match a case computed by hand, in both regimes. |
| `test_capture_ranking_waits_for_minimum_regime_observations` | A security cannot rank until it has enough observations in the active regime. |
| `test_publication_requires_ten_eligible_names` | Publication stops rather than issuing a short list. |
| `test_portfolio_holds_previous_month_picks` | Each month's return comes from the list chosen the month before. |
| `test_missing_held_return_makes_backtest_portfolio_incomplete` | Missing data for any held name makes the model return incomplete instead of reweighting. |
| `test_delisted_stock_is_not_selected` | A stock that stops trading cannot re-enter the list on a stale median. |
| `test_net_of_costs_charges_turnover` | Net returns subtract exactly 2 × turnover × cost. |
| `test_stats_known_values` | Statistics match hand-computed values. |
| `test_metrics_match_empyrical` | Return, volatility, drawdown, Sharpe and Sortino match the independent `empyrical` library to 1e-9. |
| `test_min_variance_matches_cvxpy`, `test_frontier_points_match_cvxpy` | Frontier portfolios match the independent `cvxpy` solver. |
| `test_monthly_keeps_one_row_per_closed_month` | Vendor data becomes one month-end value per closed month; the current month never enters. |
| `test_crosscheck_flags_a_diverging_series` | The vendor cross-check flags a series that diverges and passes one that matches. |
| `test_crosscheck_blocks_missing_or_insufficient_secondary_history` | Missing and short secondary histories are reported distinctly and block publication. |
| `test_empty_vendor_cache_prevents_partial_price_table` | An empty vendor cache cannot produce a partial price table. |
| `test_verify_list_blocks_unconfirmed_or_different_months` | Publication is blocked when the second vendor lacks the latest month of a list member, or differs by more than 1 point in it. |
| `test_max_sharpe_close_to_cvxpy` | The grid's maximum Sharpe is within 1% of the exact tangency portfolio. |

## Second-source cross-check (`crosscheck.py`)

Every Tiingo series is compared with Alpha Vantage, an independent vendor, on monthly returns. Each series needs at least 24 overlapping months; missing history, insufficient history, a correlation below 0.98, or a typical monthly gap above 0.5 percentage points blocks publication. In addition, the latest month of the benchmark and of each list member must be present at both vendors and agree within 1 percentage point (`crosscheck.verify_list`). The result is stored in each publication's manifest and shown on its page.

## Data validation against Bloomberg (`validate_data.py`)

Compares a vendor against Bloomberg month by month over 2008-2020. Results for the Alpha Vantage series checked so far:

- **U.S.-listed stocks and ADRs:** correlation 1.00 and a typical gap of 0.00 percentage points in months without dividends.
- **Benchmark (ACWX against the MXWDU index):** correlation 0.99; the gap is the ETF's dividend yield and fees.
- **Over-the-counter ADRs standing in for foreign listings:** correlation 0.51 to 0.93. These were removed (see [DATA.md](DATA.md)).

## Issues found and fixed

| Issue | Effect | Fix |
|---|---|---|
| A stock that stopped trading kept its last median and stayed eligible. | It could top the ranking for years after delisting. | Only stocks that traded that month are ranked (`backtest`). |
| Over-the-counter ADRs did not match the original series. | Two of them were on the current list. | Removed from the universe. |
| Rendering: signs disappeared in one typeface; a hyphen was replaced by a minus sign. | Wrong-looking figures in images and text. | Fixed in `publish.py`. |
