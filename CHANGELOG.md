# Changelog

All changes that affect how lists are computed or published. Dates are when the change reached `master`.

## 2026-12-12

- **Added:** each capture requires 12 valid observations in its regime; publication stops if fewer than ten securities qualify.
- **Changed:** empty vendor caches and incomplete or mismatched secondary-vendor coverage block publication instead of allowing a partial universe.
- **Changed:** missing prices for a held position make the backtest or published-record return incomplete; metrics are withheld rather than silently reweighted or treated as an assumed total loss.

## 2026-12-11

Changes after an external review, before the first published list.

- **Changed:** the published record is measured from the first U.S. close after each list's publication to the first close after the next (`track.py`), against the universe at equal weights, ACWI and ACWX over the same days. `track/picks.csv` records `published_at`. Tiingo is fetched daily (`prices_daily.csv`).
- **Added:** ACWI as a second benchmark; the universe at equal weights is presented as the fair comparison.
- **Added:** Table 3 of the methodology, recomputed on every build: paired t-statistics against the universe, ACWI and ACWX, the Sharpe standard error and the deflated Sharpe ratio (`significance.py`).
- **Changed:** the efficient frontier page says plainly that every optimized result is in hindsight (DeMiguel, Garlappi and Uppal, 2009), the capital market line stops at the maximum-Sharpe mix, and every number is published as `frontier-data.json` and in the page's HTML.
- **Changed:** the methodology declares the non-standard capture definition, reports the test of the regime switch against single-capture rankings, and adds a statistical-power limitation. The home page states that the list is an educational tool, not an investment signal.

## 2026-12-10

- **Added:** a two-page PDF report for each published list (`track/YYYY-MM.pdf`, `report.py`), linked from the site: the list with its captures, the efficient frontier, track record, method, data and reproducibility, sources and references.
- **Changed:** one format across the site: every data table uses the efficient frontier page's format, the frontier chart follows the site's theme, and chart labels no longer overlap.
- **Added:** a shadow list recorded with each publication in `track/shadow_markov.csv` (Markov regime blend, append-only, not published as a list), to test it out of sample. The published method does not change.
- **Changed:** the Alpha Vantage cross-check now blocks publication: no list is published while any series is flagged, or while the latest month of the benchmark or of a list member is unconfirmed or differs by more than 1 percentage point. During days 1-7 Alpha Vantage is refreshed daily, benchmark and list first.
- **Added:** every ticker in the site's tables links to its Yahoo Finance quote page (opens in a new tab).
- **Changed:** lists are published only by day 5 of their month, and the public record starts with January 2027 (`publish.publication_window`).
- **Added:** Sortino ratio on the efficient frontier page (cards, panel, tables, tooltips), computed with the same formula as the backtest. It does not affect how lists are chosen.
- **Changed:** TotalEnergies (TTE) removed from the universe: its primary-vendor history does not match Bloomberg (correlation 0.86). 59 names remain.
- **Removed:** the original Bloomberg data file (licensed data) and a personal identifier in a file header. `capture_model.py` now runs on current prices by default; `--bloomberg` needs a private local copy.
- **Added:** MIT license.
- **Changed:** prices now come from Tiingo (primary), cross-checked series by series against Alpha Vantage before every publication (`crosscheck.py`). Each manifest records the result.
- **Changed:** the risk-free rate now comes from FRED (TB3MS), the Federal Reserve's official series.
- **Changed:** vendor series are normalized to one value per closed month (`fetch_data.monthly`); the universe moved to `universe.py`.

## 2026-12-09

- **Fixed:** a stock that stopped trading could stay eligible for the list on a stale median. Only stocks that traded in the month are now ranked.
- **Changed:** ten over-the-counter ADRs that do not reproduce their original listings were removed from the universe (60 names remain). See `documentation/DATA.md`.
- **Added:** net-of-costs returns (10 bp per side, charged on turnover).
- **Added:** Sharpe and Sortino ratios with the 3-month Treasury bill as the risk-free rate.
- **Added:** efficient frontier (static chart in each publication, interactive page on the site).
- **Added:** reproducibility manifest for each publication (`track/YYYY-MM.json`).
- **Added:** test suite checked against `empyrical` and `cvxpy`, run on every push; data validation against Bloomberg.
- **Added:** public site on GitHub Pages and the monthly publication process.
- **Fixed:** the ranking used the current month's regime and median (look-ahead). Each list now uses data up to the previous month-end only.
