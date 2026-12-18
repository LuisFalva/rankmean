# Experiments

Ideas tested against the published method and not adopted (or not yet), with enough detail to reproduce them. A rejected idea is recorded so it is not retried blindly, and so readers can see what was tried and why the method stayed as it is.

| Date | Experiment | Verdict | Script |
|---|---|---|---|
| 2026-12-10 | [Multi-asset universe](#multi-asset-universe) | Rejected | [`experiments/multiasset.py`](../experiments/multiasset.py) |
| 2026-12-17 | [Standard capture definition](#capture-definition-window-and-stopped-securities) | Not adopted; results are robust to it | [`experiments/capture_variants.py`](../experiments/capture_variants.py) |
| 2026-12-17 | [Trailing instead of expanding window](#capture-definition-window-and-stopped-securities) | Rejected | [`experiments/capture_variants.py`](../experiments/capture_variants.py) |
| 2026-12-17 | [A held security that stops trading counted as a loss](#capture-definition-window-and-stopped-securities) | Costs 0.7 pp a year in the worst case; disclosed | [`experiments/capture_variants.py`](../experiments/capture_variants.py) |
| 2026-12-10 | [Markov regime blend](#markov-regime-blend) | Not adopted; recorded as a shadow list from January 2027 | [`experiments/markov.py`](../experiments/markov.py), [`shadow.py`](../shadow.py) |

## Multi-asset universe

**Question.** Does the list improve if the universe also holds bonds, commodities, real estate and bitcoin, not only stocks and equity ETFs?

**Verdict: rejected.** The only gain comes from bitcoin in 2011-2017, a one-off rise that cannot be expected to repeat. Without bitcoin, or after it, the multi-asset list is worse than the published one on every measure, and it lost more in 2022, the year it was meant to protect.

### Setup

Same code, parameters and costs as the published list (`capture_model.backtest`: top 10, equal weights, 24-month warm-up, 10 bp per side). Only the universe changes.

| Added | Tickers | Source |
|---|---|---|
| Bonds | SHY, IEF, TLT, TIP, LQD, HYG, EMB | Tiingo, adjusted monthly |
| Commodities | DBC, USO, DBA (GLD, SLV, PALL were already in the universe) | Tiingo, adjusted monthly |
| Real estate | VNQ, VNQI | Tiingo, adjusted monthly |
| Crypto | Bitcoin (BTC-USD), from August 2011 | Tiingo crypto, daily close |
| Benchmark only | AGG, for a 60/40 portfolio (60% ACWX, 40% AGG, rebalanced monthly) | Tiingo, adjusted monthly |

| Variant | Universe |
|---|---|
| A | The published universe: 59 stocks and ETFs |
| B | A plus the 13 new series |
| C | B without bitcoin |
| D | B, with every series eligible only after 36 months of prices |

### Results

April 2010 to November 2026, 200 months, net of costs. Sharpe and Sortino use the 3-month Treasury bill (FRED TB3MS).

| Variant | Return/yr | Volatility | Sharpe | Sortino | Max drawdown | 2022 | Sharpe 2010-17 | Sharpe 2018-26 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **A. Published universe** | **+13.8%** | 16.4% | **0.78** | 1.32 | −27.2% | −15.3% | 0.82 | **0.75** |
| B. Multi-asset | +18.8% | 19.1% | 0.91 | 1.96 | −34.6% | −24.1% | 1.32 | 0.48 |
| C. Multi-asset, no bitcoin | +11.4% | 14.3% | 0.72 | 1.21 | −30.0% | −17.1% | 0.99 | 0.54 |
| D. Multi-asset, 36-month minimum | +10.6% | 14.3% | 0.66 | 1.04 | −34.9% | −27.4% | 1.10 | 0.44 |
| ACWX (global stocks) | +6.1% | 15.4% | 0.36 | 0.54 | −28.3% | −16.0% | 0.40 | 0.33 |
| 60/40 (ACWX and AGG) | +4.8% | 9.9% | 0.38 | 0.56 | −22.9% | −14.6% | 0.54 | 0.25 |

Share of list slots by asset class in variant B, by the market's direction in the month the list was chosen:

| Asset class | After an up month | After a down month |
|---|---:|---:|
| Equities | 89.1% | 27.5% |
| Bonds | 0.0% | 59.2% |
| Commodities | 3.3% | 9.5% |
| Crypto | 7.6% | 3.8% |
| Real estate | 0.0% | 0.0% |

### Why it was rejected

1. **The gain is bitcoin's early years.** Variant B beats A only in 2010-2017 (Sharpe 1.32 against 0.82). From 2018 it is worse (0.48 against 0.75). Variant C, the same universe without bitcoin, is worse than A over the whole period.
2. **The list swings between all-risk and all-shelter.** Ranking by up capture after rising months picks the most volatile assets; ranking by down capture after falling months picks Treasury bonds, whose capture is near zero or negative. The protection is small: the average down month improves only from −2.4% to −1.7%.
3. **It failed when it was most needed.** In 2022 stocks and bonds fell together, and the multi-asset list lost 24.1% against 15.3% for the published one. Its maximum drawdown is deeper in every variant.
4. **Requiring history makes it worse (variant D)**, because it removes part of bitcoin's early luck and leaves the swings.

> [!NOTE]
> Bitcoin prices before 2014 come from early exchanges such as Mt. Gox and are less reliable than exchange-traded prices. This weakens the case for variant B further; it does not change the verdict.

> [!WARNING]
> Like every backtest, these figures are computed with hindsight. They show that the idea did not help in the past, not what it would do in the future.

### Reproducing it

The extra series are downloaded once into `cache/experiment/` and never enter `prices.csv`.

```bash
python fetch_data.py --source tiingo        # prices.csv for the published universe
python experiments/multiasset.py            # downloads the extra series, then prints the tables
python experiments/multiasset.py --offline  # reruns from cache/experiment/ only
```

Monthly returns of every variant are written to `cache/experiment/multiasset_returns.csv`.

## Markov regime blend

**Question.** The published rule assumes next month repeats this month's direction: after a rising month it ranks by up capture, after a falling one by down capture. Does a probabilistic version do better?

**Verdict: not adopted; recorded as a shadow list.** The blend improves the full-period results and cuts turnover by two thirds, but the gain is not statistically distinguishable from chance and it is concentrated in 2010-2017. From January 2027 its list is recorded every month next to the published one, never published as a list, so it can be judged out of sample before any change to the method.

### The market's memory

ACWX, 224 months:

| Measure | Value |
|---|---:|
| P(up) | 0.57 |
| P(up next \| up now) | 0.61 |
| P(up next \| down now) | 0.52 |
| Last month's direction repeats | 56% of months |

After a falling month the next one is close to a coin flip, so switching wholesale to down capture rests on a weak forecast.

### Setup

Same captures, code, parameters and costs as the published list (top 10, equal weights, 24-month warm-up, 10 bp per side). Only the ranking changes. Ranks are percentiles among the names trading that month.

| Variant | Ranking |
|---|---|
| A | Published: up capture after a rising month, down capture after a falling one |
| B | Always up capture |
| C | Always down capture |
| D | Markov blend: `p * up-rank + (1 - p) * down-rank`, with `p = P(up next | this month's direction)` |
| E | Unconditional blend: the same with `p = P(up)`, no memory of the last month |

The transition probabilities are re-estimated every month from the transitions seen so far, with a Laplace prior of one up and one down transition from each state, so no future data is used (`test_shadow_markov_no_lookahead`).

### Results

April 2010 to November 2026, 200 months, net of costs. The t-statistic tests the monthly return difference against A.

| Variant | Return/yr | Sharpe | Sortino | Max drawdown | Turnover/month | Sharpe 2010-17 | Sharpe 2018-26 | t vs A |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **A. Published** | +13.8% | 0.78 | 1.32 | −27.2% | 45% | 0.82 | **0.75** | |
| B. Always up capture | +14.6% | 0.67 | 1.12 | −32.2% | 4% | 0.72 | 0.62 | 0.56 |
| C. Always down capture | +9.3% | 0.61 | 0.95 | −24.7% | 3% | 0.77 | 0.48 | −1.91 |
| **D. Markov blend** | **+15.9%** | **0.86** | **1.47** | −28.0% | **14%** | 1.02 | 0.72 | 0.90 |
| E. Unconditional blend | +14.8% | 0.78 | 1.29 | −30.2% | 7% | 0.97 | 0.63 | 0.47 |
| ACWX | +6.1% | 0.36 | 0.54 | −28.3% | | 0.40 | 0.33 | |

Sensitivity to transaction costs (Sharpe):

| Cost per side | A. Published | D. Markov blend |
|---|---:|---:|
| 10 bp | 0.78 | 0.86 |
| 25 bp | 0.68 | 0.83 |
| 50 bp | 0.52 | 0.78 |

### Reading

1. **For the blend.** Better on every full-period measure but drawdown, a third of the turnover, and an advantage that widens with realistic retail costs. The Markov memory matters: the unconditional blend (E) does not beat A on Sharpe.
2. **Against it.** A t-statistic of 0.90 is far from conclusive. It beats A in 10 of 17 calendar years, trails it from 2018 (Sharpe 0.72 against 0.75) and lost about 14 points in each of 2025 and 2026. The two lists share 5 of 10 names on average, so adopting it would be a material change.
3. **On the published rule.** Even with a weak forecast, the hard switch beats both single-capture rules on Sharpe: down capture works as defensive diversification more than as a prediction.

> [!WARNING]
> Like every backtest, these figures are computed with hindsight. Choosing the blend because it won this comparison would itself be a form of overfitting; the shadow record is the test that avoids it.

### Shadow list

| Item | Detail |
|---|---|
| What | Variant D's top 10 and the probability `p_up` used, for every published month |
| When | In the same run that publishes the official list, from January 2027 |
| Where | `track/shadow_markov.csv`, append-only like `track/picks.csv` (checked in CI) |
| Published? | No. It is not shown as a list on the site and is not a recommendation |
| Review | `python shadow.py` compares both track records; a decision needs at least 12 months, ideally 24 |
| Adoption rule | Only if it beats the published list out of sample on Sharpe and drawdown, then recorded in the CHANGELOG and the methodology |

### Reproducing it

```bash
python experiments/markov.py   # backtest tables above
python shadow.py               # shadow against published, once months have closed
```

## Capture definition, window and stopped securities

**Questions.** The published capture (expanding median of monthly ratios, see [METHODOLOGY.md](METHODOLOGY.md)) is not the industry-standard one. Do the results depend on that choice? Would a trailing window, which forgets old months, do better? And how much would the backtest lose if a held security that stops trading were counted as a total loss?

**Verdicts.**

| Question | Verdict |
|---|---|
| Standard definition | Not adopted. Same return (+14.4%), Sharpe 0.78 against 0.81, t = 0.14, with 7 of 10 names in common: the edge does not depend on the non-standard definition |
| Trailing window | Rejected. Worse on every full-period measure; 36 months is significantly worse than expanding (t = −2.02) and leaves 16 months without a list |
| Stopped security as a loss | Worst case costs 1.2 pp a year (Sharpe 0.81 to 0.73). It happened once; the published backtest withholds that month and the figure is disclosed here |

### Setup

Same switch rule, 12-observation minimum per regime, code, parameters and costs as the published list (top 10, equal weights, 24-month warm-up, 10 bp per side). Variant A reproduces the published backtest exactly; the script checks it.

| Variant | Capture |
|---|---|
| A | Published: expanding median of `stock return / benchmark return` over rising (falling) months |
| B | Standard (Morningstar; reference 1 of the methodology): the stock's geometric mean return over the benchmark's rising (falling) months it traded, divided by the benchmark's over the same months; expanding |
| C | A over a trailing 36-month window |
| D | A over a trailing 60-month window |
| E | B over a trailing 60-month window |
| F | A's list, but a held security returns −100% in its first month without a price |

In trailing variants the 12-observation minimum applies within the window.

### Results

April 2010 to November 2026, 200 months, net of costs. Sharpe and Sortino use the 3-month Treasury bill. The t-statistics test the monthly return difference over common months (paired). "No result" counts months without a return: a held name had no price, so the month is withheld, or no security had enough observations for a list.

| Variant | Return/yr | Sharpe | Sortino | Max drawdown | Turnover/month | Sharpe 2010-17 | Sharpe 2018-26 | t vs A | t vs universe | Names shared with A | No result |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **A. Published** | **+14.4%** | **0.81** | **1.38** | −27.2% | 45% | **0.82** | 0.80 | | 1.52 | 10 | 2 |
| B. Standard, expanding | **+14.4%** | 0.78 | 1.29 | **−24.6%** | 48% | 0.74 | **0.81** | 0.14 | 1.36 | 7.0 | 2 |
| C. Median, trailing 36 | +11.1% | 0.65 | 1.03 | −35.0% | 45% | 0.55 | 0.75 | −2.02 | −0.49 | 5.6 | 17 |
| D. Median, trailing 60 | +12.2% | 0.70 | 1.11 | −32.5% | 45% | 0.78 | 0.63 | −1.01 | 0.77 | 7.2 | 1 |
| E. Standard, trailing 60 | +11.5% | 0.65 | 1.05 | −32.1% | 48% | 0.71 | 0.61 | −1.42 | 0.37 | 6.1 | 2 |
| F. Stopped = −100% | +13.2% | 0.73 | 1.19 | −28.7% | 45% | 0.82 | 0.66 | | 1.19 | 10 | 1 |
| Universe, equal-weighted | +10.1% | 0.59 | 0.93 | −24.2% | | 0.69 | 0.51 | | | | |
| ACWX | +6.1% | 0.36 | 0.54 | −28.3% | | 0.40 | 0.33 | | | | |

Every variant misses April 2010, the first month after the warm-up. F has no t against A because the two differ only in the month A withholds.

> [!NOTE]
> The figures for A differ from the earlier experiments on this page (+13.8%, Sharpe 0.78) because of the 2026-12-12 rules in the [CHANGELOG](../CHANGELOG.md): a 12-observation minimum per regime and withholding a month in which a held name has no price.

### Reading

1. **Definition.** The standard capture picks three different names a month on average and lands in the same place: the same return, a shallower drawdown, a slightly lower Sharpe and a difference indistinguishable from zero. Switching would change the list without evidence of a gain, so the published definition stays. Its result is not an artefact of the non-standard measure.
2. **Window.** Forgetting old months hurts, and the shorter the window the more. The model's signal is a slow-moving trait of each security; short windows mostly add noise from a handful of recent months. A 36-month window also runs out of falling months in long bull markets (2019-2020, 2026), leaving no valid list.
3. **Stopped securities.** Two series stop trading in the data: TTM (Tata Motors ADR) after January 2023 and BRFS after September 2025. Only TTM was on the list when it stopped, in February 2023. Its ADR programme ended and holders received the underlying Indian shares, so −100% is a deliberately harsh bound, not what a holder lost.
4. **What this does not test.** The universe was fixed in 2020 from securities alive then, so names that failed before 2020 are not in the data at all. Variant F measures only the treatment of the two that stopped later. The survivorship limitation in the methodology stands; the published record from January 2027 is free of it.

> [!WARNING]
> Like every backtest, these figures are computed with hindsight. None of these variants is adopted; they show how sensitive the published result is to choices made in advance.

### Reproducing it

```bash
python experiments/capture_variants.py   # tables above; monthly returns to cache/experiment/capture_variants_returns.csv
```
