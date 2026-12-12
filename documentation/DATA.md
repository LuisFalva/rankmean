# Data

## Sources

| Data | Source | Notes |
|---|---|---|
| Monthly prices (primary) | Tiingo end-of-day prices, resampled to month-end | Adjusted for dividends and splits. Builds `prices.csv`, the table the model uses. |
| Daily prices (primary) | Tiingo end-of-day, adjusted, in `cache/tiingo_daily/` | Month-end closes for the model (`prices.csv`) and daily closes to measure each published list from its publication day (`prices_daily.csv`). |
| Second benchmark | Tiingo, ACWI (`benchmarks.csv`) | The global market including the U.S., for comparison only; not part of the universe. |
| Monthly prices (cross-check) | Alpha Vantage `TIME_SERIES_MONTHLY_ADJUSTED` | Independent vendor, used only to verify Tiingo series by series (`crosscheck.py`). |
| Risk-free rate | FRED series TB3MS (Federal Reserve Bank of St. Louis) | 3-month Treasury bill, monthly average, annual percentage converted to a monthly rate. |
| Original study | Bloomberg, 2007-2020, price only | Defined the universe and is the reference for `validate_data.py`. Licensed data: kept privately by the author, not distributed. |
| Vendor caches | `cache/tiingo/`, `cache/alphavantage/`, `cache/fred/` | Never committed: the vendors' terms do not allow redistributing their data. |
| News headlines | Google News search restricted to an allowlist of newsrooms | Headline, outlet, date and link only (`fetch_news.py`). |

## Universe

The universe comes from the original 2020 study: 59 U.S.-listed stocks, ADRs and ETFs after the exclusions below. It is fixed in `universe.py` (`SYMBOLS`).

### Substitutions

| Original series | Used instead | Reason |
|---|---|---|
| MXWDU Index (MSCI ACWI ex USA) | ACWX | Investable ETF tracking the same index |
| GC1 Comdty (gold future) | GLD | Physically backed gold ETF |
| PA1 COMB Comdty (palladium future) | PALL | Physically backed palladium ETF |
| SNE US Equity | SONY | Ticker change |
| TOT US Equity | TTE | Ticker change (TotalEnergies) |
| BRK/B US Equity | BRK-B | Ticker format |

### Exclusions

Eleven series were removed. Ten non-U.S. listings were removed because their over-the-counter ADRs do not reproduce the original series. Against Bloomberg, their monthly returns correlate between 0.51 and 0.93, while every U.S.-listed name scores 1.00. Bayer, Vinci and Iberdrola were removed for the same substitution without data to test them.

| Original listing | ADR tested | Correlation |
|---|---|---|
| Keyence (6861 JT) | KYCCF | 0.51 |
| Nestlé (NESN SW) | NSRGY | 0.51 |
| Airbus (AIR FP) | EADSY | 0.57 |
| LVMH (MC FP) | LVMUY | 0.77 |
| Kering (KER FP) | PPRUY | 0.85 |
| Ubisoft (UBI FP) | UBSFY | 0.87 |
| Adidas (ADS GR) | ADDYY | 0.93 |
| Bayer (BAYN GR) | BAYRY | not tested |
| Vinci (DG FP) | VCISY | not tested |
| Iberdrola (IBE SM) | IBDRY | not tested |
| TotalEnergies (TOT US) | TTE (U.S. listing) | 0.86 on Tiingo: zero-return and stale months around the 2021 ticker change |

## Known limitations

- **Survivorship bias:** the universe was chosen in 2020 from names that existed then. Backtest results before 2020 are flattered by that choice; the published track record (from January 2027) is not.
- **Delistings and missing prices:** a stock that stops trading leaves the ranking. If a held position has a missing or invalid endpoint price, its portfolio period is marked incomplete instead of dropping the name from the average or assuming a total loss. Verified terminal delisting returns are not yet integrated.
- **Execution:** returns assume trading at the month-end close used for the signal.

## Coverage safeguards

An empty or stale required vendor cache prevents the price table from being written; the pipeline does not publish a partial universe. A publication also requires every universe series to have at least 24 overlapping months in the second vendor, no flagged vendor mismatch, a confirmed latest benchmark month, and exactly ten eligible securities.

## Month-end normalization

Every vendor series is reduced to one value per month, the last adjusted close of the month, dated at the last business day. The current month is dropped until it closes, so an unfinished month can never enter a calculation (`fetch_data.monthly`).

## Validation

- **Against Bloomberg:** `python validate_data.py --source tiingo` (or `alphavantage`) compares monthly returns with Bloomberg over 2008-2020 and flags any series with a correlation below 0.95 or a typical gap above 1.5 percentage points.
- **Between vendors:** `python crosscheck.py` compares Tiingo with Alpha Vantage over every month they share and flags any series with a correlation below 0.98 or a typical gap above 0.5 percentage points. Each publication's manifest records the result.
