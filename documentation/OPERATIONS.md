# Operations: recalculation and reporting

## Calendar

Everything runs on GitHub's servers through the [`update`](../.github/workflows/update.yml) workflow, every day at 02:30 UTC (20:30 in Mexico City). Each run does only what is due:

| When | What runs | Output |
|---|---|---|
| Every day | FRED risk-free rate and up to 25 Alpha Vantage series (the cross-check vendor, limited to 25 requests a day); on days 1-7 every series is refreshed, the benchmark and the current list first | Actions cache |
| Days 1-7 of each month | Tiingo prices (about an hour: 50 at once, the rest when the hourly allowance renews); once they reach the previous month-end and Alpha Vantage confirms that month, `publish.py`, which only publishes by day 5 | `track/YYYY-MM.*`, including the PDF report (`report.py`, printed by headless Chrome; skipped with a warning if Chrome is missing) |
| Mondays | `fetch_news.py` | `news/news.json` |
| After any change | `build_site.py`, then a commit and a GitHub Pages build | `docs/` |

Vendor data is kept in the Actions cache between runs and is never committed. Every run is listed publicly under the repository's Actions tab, and GitHub emails the owner when a run fails. The workflow can also be started by hand from that tab.

## Guarantees

1. **A list is published only after its data is complete, and only by day 5 of its month.** `publish.py` stops unless prices reach the close of the previous month, and refuses to publish later in the month: returns run from the previous month-end close, so a late list would count days already known. The first public list is January 2027.
2. **A published list is never rewritten.** `publish.py` refuses to overwrite a month, and the continuous-integration check `tools/check_append_only.py` fails any commit that alters an existing row of `track/picks.csv`.
3. **Every list can be reproduced.** `track/YYYY-MM.json` records the code commit, a SHA-256 fingerprint of the price data, the parameters, the market regime and each pick's capture values. Checking out that commit with the same data reproduces the list.
4. **Prices are confirmed by a second vendor, or nothing is published.** Before each publication the Tiingo series are compared with Alpha Vantage, and **publication stops** if any series is flagged, or if Alpha Vantage does not yet confirm the latest month of the benchmark and of every list member, or differs from Tiingo by more than 1 percentage point in that month. The workflow then retries the next day; a list still unconfirmed after day 5 is skipped. The manifest records the result. To see what blocks a publication: `python crosscheck.py` (all series) and `python publish.py --dry-run`.
5. **The record measures what a reader could earn.** Each list counts from the first U.S. close after its publication time (`published_at` in `track/picks.csv`) to the first close after the next list, on daily prices (`prices_daily.csv`, `track.py`). The site recomputes it on every build; the previous list's last day is provisional until the next trading close. `python track.py` prints it.
6. **A shadow list is recorded, not published.** In the same run, `publish.py` appends to `track/shadow_markov.csv` the list an alternative ranking would have chosen ([EXPERIMENTS.md](EXPERIMENTS.md#markov-regime-blend)); `python shadow.py` compares both records.
7. **The code is tested on every change.** The test suite runs on GitHub Actions for every push and pull request; the badge in the README shows the latest result.

## Reproducing a list

```bash
git checkout <commit from track/YYYY-MM.json>
python fetch_data.py --source fred && python fetch_data.py --source tiingo   # needs TIINGO_API_KEY
shasum -a 256 prices.csv             # compare with data.prices_sha256
python publish.py --dry-run          # prints the same list
```

Adjusted prices are revised whenever a company pays a dividend or splits, so a later download can differ slightly from the one fingerprinted. The capture values in the manifest let you confirm the ranking even then.

## When a list is not published

`publish.py` stops quietly when the data is not ready, so the workflow checks the outcome itself (`tools/check_published.py`).

| Day of the month | List missing | What happens |
|---|---|---|
| 1-2 | Normal: data may still be arriving | Nothing; the workflow retries the next day |
| 3-5 | Late | The run fails and GitHub emails the repository owner. The log shows the reason `publish.py` gave, such as a series not yet confirmed by Alpha Vantage |
| 6-7 | Skipped | The run fails again, saying the month is skipped |

To see the reason locally: `python publish.py --dry-run` and `python crosscheck.py`.

## Rehearsal

Runs the whole publication on GitHub as if on another date, without pushing anything: no commit reaches `master`, the site and the record do not change. Use it after any change to the pipeline.

```bash
gh workflow run update.yml -f rehearsal=true -f rehearsal_date=2026-12-03 -f rehearsal_first_list=2026-12
```

| Input | Meaning |
|---|---|
| `rehearsal_date` | The date to pretend. Pick day 1-5 of the month after the last closed month in the data |
| `rehearsal_first_list` | The first public list to pretend, so that month can be published |

The run commits locally, checks the append-only record, prints what would be committed and keeps the generated files as the artifact `rehearsal-output`. Vendor downloads are real and count against the daily allowances.

## Rotating an API key

Keys live in three places: the macOS Keychain, `~/dev/.env` and the repository secrets. A key changed in one place only breaks the next run (the run fails and GitHub emails the owner).

1. Create the new key at the vendor (Tiingo: account, API token; Alpha Vantage: request a new key) and revoke the old one.
2. Update the three places in one go:

```bash
read -rs "KEY?New Tiingo key: "; echo
security add-generic-password -U -s tiingo-api-key -a "$USER" -w "$KEY"
sed -i '' "s|^TIINGO_API_KEY=.*|TIINGO_API_KEY=$KEY|" ~/dev/.env
printf %s "$KEY" | gh secret set TIINGO_API_KEY -R LuisFalva/rankmean
unset KEY
```

For Alpha Vantage, the same with `alphavantage-api-key` and `ALPHAVANTAGE_API_KEY`.

3. Confirm with a rehearsal or `gh workflow run update.yml -f force_tiingo=true`.

> [!WARNING]
> Never paste a key into a chat, an issue or a commit. If one is exposed, rotate it.
