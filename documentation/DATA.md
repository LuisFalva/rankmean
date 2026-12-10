# Data

## Sources

| Data | Source | Notes |
|---|---|---|
| Monthly prices | Alpha Vantage `TIME_SERIES_MONTHLY_ADJUSTED` | Adjusted for dividends and splits. Cached in `cache/`, never committed. |
| Risk-free rate | Alpha Vantage `TREASURY_YIELD` (3-month, monthly) | Annual yield converted to a monthly rate. |
| Original universe | `data.xlsx` (Bloomberg, 2007-2020, price only) | Defines the universe and is the reference for `validate_data.py`. |
| News headlines | Google News search restricted to an allowlist of newsrooms | Headline, outlet, date and link only (`fetch_news.py`). |

## Universe

The universe comes from the original 2020 study: 60 U.S.-listed stocks, ADRs and ETFs after the exclusions below. It is fixed in `fetch_data.py` (`SYMBOLS`).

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

Ten non-U.S. listings were removed because their over-the-counter ADRs do not reproduce the original series. Against Bloomberg, their monthly returns correlate between 0.51 and 0.93, while every U.S.-listed name scores 1.00. Bayer, Vinci and Iberdrola were removed for the same substitution without data to test them.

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

## Known limitations

- **Survivorship bias:** the universe was chosen in 2020 from names that existed then. Backtest results before 2020 are flattered by that choice; the published track record (from January 2027) is not.
- **Delistings:** a stock that stops trading leaves the ranking; if it is held that month, its missing return is excluded from the equal-weighted mean rather than counted as a loss.
- **Execution:** returns assume trading at the month-end close used for the signal.

## Validation against Bloomberg

`python validate_data.py` compares monthly returns from Alpha Vantage and Bloomberg over 2008-2020 for every series, and flags any series with a correlation below 0.95 or a typical gap above 1.5 percentage points in months without dividends.
