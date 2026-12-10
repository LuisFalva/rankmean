# Operations: recalculation and reporting

## Calendar

Everything runs on GitHub's servers through the [`update`](../.github/workflows/update.yml) workflow, every day at 02:30 UTC (20:30 in Mexico City). Each run does only what is due:

| When | What runs | Output |
|---|---|---|
| Every day | FRED risk-free rate and up to 25 Alpha Vantage series (the cross-check vendor, limited to 25 requests a day) | Actions cache |
| Days 1-7 of each month | Tiingo prices (about an hour: 50 at once, the rest when the hourly allowance renews); once they reach the previous month-end, `publish.py`, which only publishes by day 5 | `track/YYYY-MM.*` |
| Mondays | `fetch_news.py` | `news/news.json` |
| After any change | `build_site.py`, then a commit and a GitHub Pages build | `docs/` |

Vendor data is kept in the Actions cache between runs and is never committed. Every run is listed publicly under the repository's Actions tab, and GitHub emails the owner when a run fails. The workflow can also be started by hand from that tab.

## Guarantees

1. **A list is published only after its data is complete, and only by day 5 of its month.** `publish.py` stops unless prices reach the close of the previous month, and refuses to publish later in the month: returns run from the previous month-end close, so a late list would count days already known. The first public list is January 2027.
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
