# Experiments

Ideas tested against the published method and not adopted, with enough detail to reproduce them. A rejected idea is recorded so it is not retried blindly, and so readers can see what was tried and why the method stayed as it is.

| Date | Experiment | Verdict | Script |
|---|---|---|---|
| 2026-12-10 | [Multi-asset universe](#multi-asset-universe) | Rejected | [`experiments/multiasset.py`](../experiments/multiasset.py) |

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
