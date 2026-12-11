# rankmean

[![tests](https://github.com/LuisFalva/rankmean/actions/workflows/tests.yml/badge.svg)](https://github.com/LuisFalva/rankmean/actions/workflows/tests.yml)

A monthly list of the 10 stocks and ETFs that have behaved best against the global market, published with a public, timestamped and append-only track record.

**Authors:** L. Vargas, D. Jaime, José C. Jaime and J. Vargas.

**Site:** https://luisfalva.github.io/rankmean/ · **New here?** [How to read rankmean](documentation/GUIDE.md) · **Methodology:** [METHODOLOGY.md](documentation/METHODOLOGY.md) · **Architecture:** [ARCHITECTURE.md](documentation/ARCHITECTURE.md)

## How the list is built

Every stock is measured against the iShares MSCI ACWI ex U.S. ETF (ACWX):

- **Up capture:** how much it tends to rise when the market rises (median of stock return / market return over rising months).
- **Down capture:** how much it tends to fall when the market falls (the same median over falling months).

At each month-end, if the market rose, the universe is ranked by up capture (higher first); if it fell, by down capture (lower first). The top 10 are held, equal-weighted, through the following month. Only data available at that month-end is used.

The full specification, with every formula and the function that implements it, is in [METHODOLOGY.md](documentation/METHODOLOGY.md).

## Why you can check it

| Safeguard | Where |
|---|---|
| **Append-only record.** Each list is stored with its date in `track/picks.csv` and never rewritten; CI fails any commit that alters a published row. | [`track/`](track), [`tools/check_append_only.py`](tools/check_append_only.py) |
| **Reproducible publications.** Each list ships a manifest with the code commit, a SHA-256 fingerprint of the price data, the parameters, the market regime and each pick's capture values. | `track/YYYY-MM.json`, [OPERATIONS.md](documentation/OPERATIONS.md) |
| **Real track record.** Results shown on the site come from the published lists, never from the backtest. | [`publish.py`](publish.py) |
| **Independent checks.** Metrics are tested against `empyrical` and the efficient frontier against `cvxpy`; a look-ahead test proves no future data is used. Tests run on every push. | [`tests/`](tests), [VALIDATION.md](documentation/VALIDATION.md) |
| **Two independent price sources.** Tiingo prices must be confirmed by Alpha Vantage, or the list is not published; and both were validated against Bloomberg; series that fail are removed and documented. | [`crosscheck.py`](crosscheck.py), [`validate_data.py`](validate_data.py), [DATA.md](documentation/DATA.md) |
| **Documented changes.** Every change to how lists are computed is logged. | [CHANGELOG.md](CHANGELOG.md) |
| **Fixed schedule.** Prices are refreshed and the list published in the first days of every month. | [OPERATIONS.md](documentation/OPERATIONS.md) |

## Repository layout

| Path | Purpose |
|---|---|
| `capture_model.py` | Capture ratios, ranking, backtest (gross, net of costs, minimum-variance variant) and performance statistics |
| `universe.py` | The 59 tickers in the universe, substitutions and exclusions |
| `fetch_data.py` | Downloads and caches prices from Tiingo (primary) and Alpha Vantage (cross-check), and the risk-free rate from FRED |
| `crosscheck.py` | Compares the two price vendors series by series |
| `report.py` | The two-page PDF report of each published list (list, efficient frontier, data, sources, references) |
| `track.py` | The published track record, from the first close after each publication to the first close after the next |
| `significance.py` | Paired t-statistics, Sharpe standard errors and the deflated Sharpe ratio (Table 3 of the paper) |
| `shadow.py` | Records and reviews the shadow list (Markov regime blend), not published as a list |
| `publish.py` | Monthly publication: list, track record, social card, frontier chart and reproducibility manifest |
| `frontier.py`, `frontier_viz.py` | Efficient frontier (static chart and interactive page) |
| `fetch_news.py` | Recent headlines about the listed companies, from an allowlist of newsrooms |
| `build_site.py` | Builds the public site in `docs/` |
| `validate_data.py` | Compares Alpha Vantage prices with Bloomberg |
| `tools/check_append_only.py` | CI check that the published record is append-only |
| `tests/` | Test suite |
| `track/` | Published lists, manifests and images (the public record) |
| `documentation/` | Reader's guide, methodology, architecture, data, operations, validation and rejected experiments |
| `experiments/` | Scripts for ideas tested and not adopted ([EXPERIMENTS.md](documentation/EXPERIMENTS.md)); never used by the published pipeline |
| `docs/` | Generated GitHub Pages site (do not edit by hand) |

## Running it

```bash
pip install -r requirements.txt                 # pinned versions
export TIINGO_API_KEY=...                        # free key from tiingo.com
export ALPHAVANTAGE_API_KEY=...                  # free key from alphavantage.co (cross-check only)
python fetch_data.py                             # FRED, Tiingo and Alpha Vantage; rerun until complete
python crosscheck.py                             # Tiingo against Alpha Vantage, series by series
python capture_model.py                          # backtest up to the latest month-end
python publish.py --dry-run                      # this month's list, without writing anything
python frontier.py                               # efficient frontier chart
python build_site.py                             # rebuild the site in docs/

pip install -r requirements-dev.txt
python -m pytest tests                           # test suite
```

Vendor data is cached in `cache/` and never committed.

## Known limitations

- The universe was chosen in 2020, so backtest results before 2020 carry survivorship bias. The published track record, starting January 2027, does not.
- Returns assume trading at the month-end close and, in the track record, exclude transaction costs (the backtest also reports them net of 10 bp per side).
- Expected returns on the efficient frontier are estimated from the past; the frontier is for comparison, not for setting weights.

See [DATA.md](documentation/DATA.md) for the universe, substitutions and exclusions.

## License

Code and documentation: [MIT](LICENSE). Market data belongs to its vendors and is not distributed with this repository.

## Disclaimer

For educational purposes only. Not investment advice or an advisory service. Past performance does not guarantee future results.
