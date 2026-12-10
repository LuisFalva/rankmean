# Operations: recalculation and reporting

## Calendar

| When | What runs | Output |
|---|---|---|
| Days 1-6 of each month, 20:30 (Mexico City) | `fetch_data.py --max-age-days 20` refreshes FRED, Tiingo (about 80 minutes) and Alpha Vantage (about 3 days on its free plan) | `cache/`, `prices.csv`, `prices_alphavantage.csv` |
| Same days, once Tiingo prices reach the previous month-end | `publish.py` (runs the cross-check), then `build_site.py` | `track/YYYY-MM.*`, `docs/` |
| Every Monday | `fetch_news.py`, then `build_site.py` | `news/news.json`, `docs/` |

Every run that changes the record or the site is committed to this repository. The commit history is the audit trail: it shows when each list was published and what changed.

## Guarantees

1. **A list is published only after its data is complete.** `publish.py` stops unless prices reach the close of the previous month.
2. **A published list is never rewritten.** `publish.py` refuses to overwrite a month, and the continuous-integration check `tools/check_append_only.py` fails any commit that alters an existing row of `track/picks.csv`.
3. **Every list can be reproduced.** `track/YYYY-MM.json` records the code commit, a SHA-256 fingerprint of the price data, the parameters, the market regime and each pick's capture values. Checking out that commit with the same data reproduces the list.
4. **Prices are confirmed by a second vendor.** Before each publication the Tiingo series are compared with Alpha Vantage; the manifest records how many series were compared and which, if any, were flagged.
5. **The code is tested on every change.** The test suite runs on GitHub Actions for every push and pull request; the badge in the README shows the latest result.

## Reproducing a list

```bash
git checkout <commit from track/YYYY-MM.json>
python fetch_data.py --source fred && python fetch_data.py --source tiingo   # needs TIINGO_API_KEY
shasum -a 256 prices.csv             # compare with data.prices_sha256
python publish.py --dry-run          # prints the same list
```

Adjusted prices are revised whenever a company pays a dividend or splits, so a later download can differ slightly from the one fingerprinted. The capture values in the manifest let you confirm the ranking even then.
