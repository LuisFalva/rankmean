# A Regime-Conditional Capture Ranking for Global Equities

**Methodology, publication protocol and validation of the rankmean monthly list**

[L. Vargas](https://www.linkedin.com/in/luis-vargas-78835692/), [D. Jaime](https://www.linkedin.com/in/david-jaime-6ab04a42/), [José C. Jaime](https://www.linkedin.com/in/jose-c-jaime/) and [J. Vargas](https://www.linkedin.com/in/jvfavero/) · December 2026 · revised with every change to the method (see [CHANGELOG](../CHANGELOG.md))

## Abstract

We describe a monthly selection rule that ranks a fixed universe of 59 U.S.-listed stocks, ADRs and ETFs by how they have historically behaved against the global equity market. For each security we estimate an *up capture* and a *down capture*: the medians of its monthly return-to-benchmark ratios in rising and falling months. At each month-end the universe is ranked by up capture if the market rose and by down capture if it fell, and the ten best names are held, equal-weighted, for the following month. Every quantity uses only information available at the time of the decision, and the published record is measured from the first market close after each list is published. We specify each estimator, the publication protocol that makes the track record append-only and reproducible, and the tests that check the implementation against independent libraries and the data against a second vendor. In the backtest the list beats its own universe at equal weights by about 3 percentage points a year, an advantage not yet distinguishable from chance; the method is offered as a transparent, reproducible educational tool, not as an investment signal.

*Keywords:* capture ratios, portfolio selection, efficient frontier, reproducibility.

*JEL classification:* G11, G12, C58.

## 1. Introduction

Capture ratios summarize the asymmetry of a security's response to market moves: an asset that participates fully in rallies and only partially in sell-offs improves the investor's ratio of gains to losses without forecasting the market's direction [1]. The rankmean list applies that idea as a ranking rule conditioned on the most recent market regime. The design choices favor robustness and auditability over in-sample fit: medians rather than means, equal weights rather than optimized weights, and a fixed universe documented in advance.

Section 2 describes the data. Sections 3 to 5 define the estimators, the ranking and the portfolio. Section 6 defines the performance measures, Section 7 the efficient frontier used for comparison, Section 8 the publication protocol, Section 9 the validation and Section 10 the limitations.

## 2. Data

Prices are month-end closes adjusted for dividends and splits from Tiingo, confirmed series by series against Alpha Vantage, an independent vendor (Section 9). For security $i$ and month $t$ the simple return is

$$
r_{i,t} = \frac{P_{i,t}}{P_{i,t-1}} - 1 .
\tag{1}
$$

The benchmark is the iShares MSCI ACWI ex U.S. ETF (ACWX), with monthly return $b_t$. Only months that have closed enter any calculation. The risk-free rate is the 3-month U.S. Treasury bill (FRED series TB3MS), converted from an annual percentage $y_t$ to a monthly rate:

$$
r^{f}_{t} = \left(1 + \frac{y_t}{100}\right)^{1/12} - 1 .
\tag{2}
$$

The universe, its substitutions and the ten securities excluded after failing validation are listed in [DATA.md](DATA.md).

## 3. Capture ratios

At month-end $t$, define the monthly capture ratio for security $i$ as $q_{i,t} = r_{i,t} / b_t$. This is a ratio, not the excess return $r_{i,t} - b_t$. The up and down captures at $t$ are the medians of $q$ over closed months through $t$ in which the benchmark rose or fell. Because the ranking is produced after month $t$ closes, including $t$ uses only available information:

$$
\begin{aligned}
U_{i,t} &= \mathrm{median}\{\, q_{i,s} \;:\; s \le t,\ b_s > 0 \,\}, \\
D_{i,t} &= \mathrm{median}\{\, q_{i,s} \;:\; s \le t,\ b_s < 0 \,\}.
\end{aligned}
\tag{3}
$$

Months with $b_s = 0$ enter neither set, since the ratio is undefined. A small but nonzero benchmark move can still make $q$ very large. The median reduces the effect of isolated extreme ratios, but it does not eliminate the risk when such observations are frequent or dominate a regime. In the definition here, only exact zero is excluded.

Each capture is reported only after that security has at least 12 valid observations in the corresponding regime. Before then, its score is unavailable; the two regimes have separate observation counts. Twelve observations are a minimum coverage threshold, not a guarantee of statistical precision.

This is not the industry-standard definition. The usual capture ratio [1] divides the security's compounded return over the benchmark's rising (or falling) months by the benchmark's compounded return over the same months, typically over a fixed trailing window. Eq. (3) is a robust, rank-oriented variant: it reduces sensitivity to isolated months with tiny benchmark moves but cannot remove their effect when they are frequent or dominate a regime. It uses an expanding window, so a month in 2010 weighs as much as a month in 2026. Both alternatives were tested (see [EXPERIMENTS.md](EXPERIMENTS.md)): the standard definition gives practically the same results (Sharpe 0.78 against 0.81, paired t = 0.14), and trailing windows of 36 or 60 months are worse.

## 4. Ranking and selection

A security is eligible at month $t$ only if it has a return in that month and at least 12 valid observations in both regimes, $\mathcal{E}_t = \{\, i : r_{i,t} \text{ observed and } U_{i,t},D_{i,t} \text{ defined} \,\}$. A security that stops trading therefore leaves the ranking, even though its medians remain defined. The ranking score depends on the regime of month $t$:

$$
S_{i,t} =
\begin{cases}
\;\;\,U_{i,t} & \text{if } b_t > 0, \\
-D_{i,t} & \text{if } b_t < 0,
\end{cases}
\qquad i \in \mathcal{E}_t .
\tag{4}
$$

The list for month $t+1$ is the set $\mathcal{P}_{t+1}$ of the $N = 10$ eligible securities with the highest scores. Ties are broken by a fixed column order. Publication stops rather than issuing a shorter list when fewer than ten securities qualify. Because $S_{i,t}$ depends only on returns up to month $t$, the list is fully determined at the close of month $t$.

Eq. (4) implicitly bets that the market's direction persists from one month to the next, and that persistence is weak: over 2008–2026 the benchmark rose in 57% of months, rose after a rising month 61% of the time and fell after a falling month only 48% of the time, so last month's direction matched the next month's 56% of the time. The switch was therefore tested in isolation, against ranking always by up capture, always by down capture and by blends of both. Over 2010–2026, net of costs, the switch has a Sharpe ratio of 0.78 against 0.67 (always up capture) and 0.61 (always down capture): it adds value, but more as defensive diversification in falling months than as a forecast. A blend weighted by Markov transition probabilities did better (0.86) with a third of the turnover, but not significantly (t = 0.90); it is recorded as a shadow list from January 2027 rather than adopted (see [EXPERIMENTS.md](EXPERIMENTS.md)).

## 5. Portfolio returns and costs

The published list is equal-weighted. Its return in month $t+1$ is

$$
R_{t+1} = \frac{1}{\lvert \mathcal{P}_{t+1} \rvert} \sum_{i \in \mathcal{P}_{t+1}} r_{i,t+1} ,
\tag{5}
$$

The model return is reported only when every selected security has a valid return. If any held security has a missing return, the period is incomplete rather than silently reweighted. The equal-weighted universe comparison uses the securities with observed returns that month. To account for trading costs, let one-way turnover be the share of the portfolio replaced at rebalancing, $\tau_{t} = \lvert \mathcal{P}_{t+1} \setminus \mathcal{P}_{t} \rvert \,/\, \lvert \mathcal{P}_{t+1} \rvert$, with $\tau = 1$ in the first month. With a cost of $c$ per side (10 basis points by default), the net return is

$$
R^{\text{net}}_{t+1} = R_{t+1} - 2\, \tau_{t}\, c .
\tag{6}
$$

Three references are reported alongside. The equal-weighted average of all eligible securities, $R^{U}_{t}$, is the fair comparison: it holds the same securities without the ranking, so the difference isolates the ranking's contribution from that of the universe chosen. ACWI, the global equity market, and ACWX, the market outside the United States, complete the picture; most of the universe consists of non-U.S. companies and country funds listed in the U.S., which is why ACWX is the signal's benchmark, but neither index is a like-for-like comparison.

## 6. Performance measures

For a series of monthly returns $R_1, \dots, R_n$ with excess returns $e_t = R_t - r^{f}_t$ and growth of one unit $G_t = \prod_{s \le t} (1 + R_s)$:

**Table 1.** Performance measures.

| Measure | Definition |
|---|---|
| Cumulative return | $G_n - 1$ |
| Annualized return | $G_n^{12/n} - 1$ |
| Annualized volatility | $\sqrt{12}\; \hat{\sigma}(R)$ |
| Maximum drawdown | $\min_{t} \left( G_t / \max_{s \le t} G_s - 1 \right)$ |
| Sharpe ratio [2] | $\sqrt{12}\; \bar{e} \,/\, \hat{\sigma}(e)$ |
| Sortino ratio [3] | $\sqrt{12}\; \bar{e} \,/\, \sqrt{\tfrac{1}{n} \sum_{t} \min(e_t, 0)^2}$ |

Here $\hat{\sigma}$ is the sample standard deviation. The Sortino downside deviation averages over all months, counting months above the risk-free rate as zero.

<!-- RESULTS -->

The backtest is strong in absolute terms, with a net Sharpe ratio well above zero even after deflating for the variants tried [8]. The advantage that matters, over the same universe at equal weights, is about 3 percentage points a year with a t-statistic near 1.5 (Table 3): with 17 years of monthly data the standard error of a Sharpe ratio is close to 0.3 [10], so a gap of 0.2 between two Sharpe ratios is within the noise. The comparison with ACWX looks significant mainly because ACWX lagged the universe over the period. Only the published record, accumulated over several years, can settle whether the ranking adds value.

## 7. Efficient frontier

For comparison only, the long-only efficient frontier [4] of the current list is estimated over a trailing window of $T = 60$ months (36 and 120 on the interactive page), with annualized mean returns $\mu$ and covariance $\Sigma$. For each target return $m$:

$$
\min_{w} \; w^{\top} \Sigma\, w
\quad \text{subject to} \quad
\mathbf{1}^{\top} w = 1, \quad w \ge 0, \quad \mu^{\top} w = m .
\tag{7}
$$

The maximum-Sharpe portfolio is the frontier point that maximizes $(\mu^{\top} w - r^{f}) / \sqrt{w^{\top} \Sigma\, w}$; the line from $r^{f}$ through it is the capital market line [5]. Every point of the frontier, the maximum-Sharpe portfolio and the frontier of the whole universe are estimated in-sample, so they always dominate equal weights over the window shown. The gap is mostly estimation error rather than forgone return: out of sample, the equal-weighted portfolio is rarely beaten by mean-variance optimization [9]. The frontier is therefore shown only to compare risk and reward; the published list is always equal-weighted. The capital market line is drawn only up to the maximum-Sharpe portfolio, since points beyond it require borrowing, which a long-only investor does not do.

A research variant weights the same ten names to minimize variance, using only the covariance, shrunk halfway toward its diagonal [6], $\hat{\Sigma} = \tfrac{1}{2} S + \tfrac{1}{2} \mathrm{diag}(S)$, with weights capped at 25%.

## 8. Publication protocol

Each list is published once, by the fifth day of its month, after prices reach the previous month-end (Figure 1). A list that could not be published by then is skipped rather than published late, since its signal would be stale.

The published record measures what a reader could actually have earned. Each list is bought at the first U.S. close after it was published (a publication before 20:00 UTC counts that day's close) and held until the first close after the next list is published, using daily closes adjusted for dividends and splits. The universe at equal weights, ACWI and ACWX are measured over exactly the same days. Since a list is published before the market opens, the previous list's final day is known one trading day later; until then its result is marked provisional. The model itself (Sections 3–5 and the backtest in Table 2) remains defined month-end to month-end.

```mermaid
flowchart LR
  A[Close] --> B[Fetch] --> C[Verify] --> D[Rank] --> E[Publish] --> F[Record]
```

**Figure 1.** The monthly cycle, repeated every month: month-end close, price download, second-vendor verification, ranking, publication and record. Each step is automated, and each publication is committed to the public repository.

Three rules make the record verifiable:

1. **Append-only record.** Each list is added with its date to `track/picks.csv` and never rewritten. A continuous-integration check rejects any change to an existing row.
2. **Real track record.** Reported results are computed from the published lists and their publication times, never from a backtest, and recomputed every day from the public record and the daily prices.
3. **Reproducibility manifest.** Each publication stores the code commit, a SHA-256 fingerprint of the price data, the parameters, the regime that selected the ranking, the up and down capture of every pick, and the second-vendor cross-check.

The schedule and the steps to reproduce a list are in [OPERATIONS.md](OPERATIONS.md); the system design is in [ARCHITECTURE.md](ARCHITECTURE.md).

## 9. Validation

**Implementation.** The test suite runs on every change. Performance measures are compared with the independent `empyrical` library to a tolerance of $10^{-9}$; frontier portfolios with the convex solver `cvxpy`, and the grid's maximum Sharpe lies within 1% of the exact tangency portfolio. A look-ahead test alters every price after a given date and confirms that no ranking or return computed before that date changes.

**Data.** Each Tiingo series is compared with Alpha Vantage on monthly returns; a series is flagged if the correlation falls below 0.98 or the median absolute difference exceeds 0.5 percentage points. A list is published only if no series is flagged and the second vendor confirms, within 1 percentage point, the latest month of the benchmark and of each of the 10 names; otherwise publication waits, and is skipped after the fifth day of the month. Both vendors were also compared with the original Bloomberg study data for 2008–2020; U.S.-listed securities matched with a correlation of 1.00, and the over-the-counter ADRs that did not were removed. Details are in [VALIDATION.md](VALIDATION.md).

## 10. Limitations

- **Survivorship.** The universe was fixed in 2020 from securities that existed then, so backtest results before 2020, about ten of its seventeen years, are biased upward [7]. Of the two securities that stop trading later, one was held when it stopped (TTM, February 2023); the backtest withholds that month, and counting it as a total loss instead would lower the result by 1.2 pp a year. The published track record, which starts in January 2027, is not affected.
- **Selection and overfitting.** A single rule tested on one history can look better than it is; the published record, not the backtest, is the evidence that matters [8].
- **Statistical power.** The backtest advantage over the universe is not statistically significant (Table 3). Several years of published results will be needed before the list can be judged; until then it is an educational tool, not an investment signal.
- **Execution.** The backtest assumes trading at the month-end close used for the signal, which a reader could not do; the published record instead starts at the first close after publication (Section 8). Neither includes taxes; the published record excludes transaction costs, which the backtest reports net of, Eq. (6).
- **Delistings and missing prices.** A missing held price makes that portfolio period incomplete; it is not dropped from the average and is not assumed to be a total loss. A verified terminal delisting return is not yet integrated.
- **Alternatives tested.** Variations of the method that were backtested and not adopted, such as widening the universe to bonds, commodities, real estate and bitcoin, are documented with their results in [EXPERIMENTS.md](EXPERIMENTS.md). One of them, a ranking that blends up and down capture by Markov regime probabilities, is recorded every month as a shadow list from January 2027, to be judged out of sample; it is not published as a list.

## References

1. Bacon, C. R. (2008). *Practical Portfolio Performance Measurement and Attribution* (2nd ed.). Wiley.
2. Sharpe, W. F. (1966). Mutual fund performance. *Journal of Business*, 39(1), 119–138.
3. Sortino, F. A., & Price, L. N. (1994). Performance measurement in a downside risk framework. *Journal of Investing*, 3(3), 59–64.
4. Markowitz, H. (1952). Portfolio selection. *Journal of Finance*, 7(1), 77–91.
5. Sharpe, W. F. (1964). Capital asset prices: A theory of market equilibrium under conditions of risk. *Journal of Finance*, 19(3), 425–442.
6. Ledoit, O., & Wolf, M. (2004). Honey, I shrunk the sample covariance matrix. *Journal of Portfolio Management*, 30(4), 110–119.
7. Brown, S. J., Goetzmann, W., Ibbotson, R. G., & Ross, S. A. (1992). Survivorship bias in performance studies. *Review of Financial Studies*, 5(4), 553–580.
8. Bailey, D. H., & López de Prado, M. (2014). The deflated Sharpe ratio: Correcting for selection bias, backtest overfitting, and non-normality. *Journal of Portfolio Management*, 40(5), 94–107.
9. DeMiguel, V., Garlappi, L., & Uppal, R. (2009). Optimal versus naive diversification: How inefficient is the 1/N portfolio strategy? *Review of Financial Studies*, 22(5), 1915–1953.
10. Lo, A. W. (2002). The statistics of Sharpe ratios. *Financial Analysts Journal*, 58(4), 36–52.
