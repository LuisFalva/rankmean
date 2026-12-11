# How to read rankmean

A plain-language guide to every page and every number on the site. No finance background needed.

## rankmean in one minute

Every month we publish a list of 10 stocks and ETFs. They are the ones that, historically, have behaved best against the world's stock market: they tend to **rise more than the market when it rises**, or **fall less than the market when it falls**.

- **The market** is represented by ACWX, a fund that holds thousands of companies around the world. It is our yardstick.
- **The list changes every month.** Each list is meant to be held for one month, with the same amount of money in each of the 10 names.
- **Every list is kept forever, unchanged**, so anyone can check how past lists actually did.

> [!IMPORTANT]
> This is educational material, not investment advice. A good past record does not guarantee future results.

## This month's list

The home page shows the current list and how the previous one did.

| What you see | What it means | What you want to see |
|---|---|---|
| **The 10 tickers** | The stocks and ETFs on this month's list. A ticker is the short code a stock trades under (TSM is Taiwan Semiconductor). | Nothing to judge: this is the list. |
| **Track record** | How each published list did, from the first market close after it appeared to the first close after the next list: what a reader could really have earned. A † marks a result whose last day is not in yet. | |
| **Published list** | The list's gain or loss over its holding period, with equal money in each name. | Positive, and higher than the universe. |
| **Universe, equal-weighted** | All 59 stocks we follow, over the same days, without any ranking. **The fair comparison.** | Lower than the list. If the list beats this, the ranking added value. |
| **ACWI / ACWX** | The world stock market, with and without the U.S., over the same days. | Context, not the main test. |
| **Cumulative** | The total gain or loss since the first list. | Positive, and above the universe. |

**How to judge it.** One month means very little: any list can lose in a bad month or win in a good one. What matters is the record over many months, ideally a year or more. A healthy pattern is a list that **loses less than the market in bad months** and **keeps up or wins in good months**.

**Example.** If in a month the list did −1.0% and ACWX did −4.0%, the list lost money but lost much less than the market. That is the list doing its job.

## The archive

At the bottom of the home page, every past list appears with a tag:

| Tag | Meaning |
|---|---|
| **Published** | The list was published on that date and never changed. This is the real track record. |
| **Backtest** | The list was *not* published at the time. It shows what today's method would have chosen back then, using today's data. Useful to understand the method, but it is not proof: it was computed after the fact. |

Each month has its own page with the 10 names, the result of that month and, for published lists, a *Reproduce this list* card with everything needed to verify it.

## The efficient frontier (the calculator)

This page answers one question: **with the same 10 stocks, could you have mixed them better?**

### The three cards at the top

| Card | What it is | What you want to see |
|---|---|---|
| **Equal-weighted list** | The published list: same money in each stock. | A Sharpe ratio above the market's. |
| **Maximum Sharpe, in hindsight** | The mix of the same 10 stocks that would have been best over the period shown. | It always looks better, because it is chosen after the fact. Out of sample, equal weights are hard to beat. |
| **Global market (ACWX)** | The world market. | The number to beat. |

The big number on each card is the **Sharpe ratio**: how much return you got for each unit of risk. The small line below adds the **Sortino ratio**, which only counts the drops. For both, higher is better (see the glossary).

### The chart

- **Moving right** means more risk (the price swings more).
- **Moving up** means more expected return.
- **The best place is up and to the left:** high return with low risk.

| Element | What it is |
|---|---|
| **Gray dots with tickers** | Each stock on the list, on its own. |
| **The purple cloud** | Thousands of random ways to split money across the 10 stocks. Darker dots earn more return for their risk. |
| **The solid line (frontier)** | The best mixes possible: for each level of risk, nothing earns more. Nothing can sit above it. |
| **The dashed line** (turn on *Universe frontier*) | The same frontier with all 59 stocks, also in hindsight. It sits higher mainly because optimizing over more stocks fits the past better, not because better mixes were knowable in advance. |
| **The dotted straight line** | The capital market line: mixing the maximum-Sharpe portfolio with safe Treasury bills. It stops at the maximum-Sharpe point, because going further would mean borrowing. |
| **Colored points** | Blue: the published list. Green: the safest mix (minimum variance). Ring: the best mix (maximum Sharpe). Orange: the market. |

### Using it step by step

1. **Pick a period** at *Estimated over*: 3, 5 or 10 years of history. If the picture changes a lot between periods, the conclusions are fragile.
2. **Move the *Target risk* slider.** The point travels along the frontier and the panel shows how the money would be split. Further right means more return, but more ups and downs.
3. **Use the three buttons** to jump to the safest mix, the best mix or the published list.
4. **Read the four numbers** (expected return, volatility, Sharpe, Sortino) for the mix you picked.
5. **Read the weights.** Long bars are the stocks that mix relies on. Mixes that put most of the money in one or two stocks are riskier than they look.
6. **Turn layers on and off** (cloud, universe frontier, market line) to see each one clearly.
7. **Open *View the data as a table*** for every number, including the expected return, volatility, Sharpe and Sortino of each stock.

> [!WARNING]
> The frontier uses past returns, which are noisy. The "best mix" would almost certainly not stay best in the future. Use it to compare risk and reward, not to decide how much to buy.

## Glossary: what each number means and what is good

| Term | In plain words | Good value | Sign |
|---|---|---|---|
| **Return** | How much an investment gained or lost, in percent. | Higher is better. | Positive means it gained; negative means it lost. |
| **Up capture** | When the market rises 1%, how much the stock tends to rise. 1.5 means about 1.5%. | Higher is better (above 1 means it rises more than the market). | Usually positive. |
| **Down capture** | When the market falls 1%, how much the stock tends to fall. 0.5 means about 0.5%. | Lower is better (below 1 means it falls less than the market). | Negative is excellent: it tends to rise when the market falls. |
| **Volatility** | How much the price swings, per year. 15% is typical for a broad market. | Lower is calmer. | Never negative. |
| **Expected return** | The average yearly return over the period studied. It is an estimate from the past, not a promise. | Higher is better. | Can be negative. |
| **Sharpe ratio** | Return earned above safe Treasury bills, per unit of volatility. | Above 1 is very good; 0.5 to 1 is good; 0 to 0.5 is weak. | Negative means you would have done better in Treasury bills. |
| **Sortino ratio** | Like Sharpe, but only counts the bad swings (the drops). | Higher is better; usually larger than Sharpe. | Negative means worse than Treasury bills. |
| **Maximum drawdown** | The worst drop from a peak to a later low. | Closer to 0% is better. | Always zero or negative. |
| **Risk-free rate** | What 3-month U.S. Treasury bills pay, the safest investment. Used as the bar to clear. | Not good or bad; it is the reference. | Positive. |
| **Weight** | The share of money in each stock. All weights add up to 100%. | No good value; very large single weights mean concentration. | Never negative (no short selling). |
| **Turnover** | The share of the list that changes from one month to the next. | Lower means fewer trades and lower costs. | Never negative. |

## What to expect over time

- **Some months will be negative.** No method wins every month. Judge the record over at least a year.
- **The list aims to behave better than the market across ups and downs**, not to win every single month.
- **Sharpe and Sortino of the published record appear after 12 published months**, because with fewer months they are mostly noise. The frontier page shows them from the start, estimated from past prices.
- **Backtest results look better than real ones usually do**: they are computed with hindsight. The published record, starting January 2027, is the real test.
- **The backtest edge is not proven.** Over 2010-2026 the list beat its own universe by about 3 percentage points a year, but with a monthly record that long the difference is not statistically significant. Several years of published results are needed.

## Frequently asked questions

**Is this a recommendation to buy?** No. It is educational material and a public experiment, with its full method and record open to inspection.

**How often does it update?** The list once a month, in the first days of the month. The news section every week.

**Why equal weights and not the "best mix"?** Because the best mix is chosen with hindsight and is unstable. Equal weights are simple, transparent and hard to overfit.

**How do I know past lists were not changed?** Every list is stored in a public file whose history is kept by GitHub, and an automatic check rejects any change to a published row. See the [methodology](METHODOLOGY.md).
