# -*- coding: utf-8 -*-
"""
Is the ranking's advantage distinguishable from luck? Three standard checks on monthly returns.

- Paired t-statistic of the monthly difference between two strategies (same months).
- Standard error of an annualized Sharpe ratio under i.i.d. returns (Lo, 2002).
- Deflated Sharpe ratio (Bailey and López de Prado, 2014): the probability that the true
  Sharpe ratio is above zero after accounting for the number of variants tried, the length
  of the record and the skewness and kurtosis of returns.

Reported in Table 3 of the methodology paper (build_site.py), recomputed on every build.
"""

import numpy as np
import pandas as pd
from scipy.stats import kurtosis, norm, skew

EULER = 0.5772156649


def paired_t(a, b):
    """t-statistic and annualized mean of the monthly difference a - b over common months."""
    d = (pd.Series(a) - pd.Series(b)).dropna()
    if len(d) < 3 or d.std() == 0:
        return np.nan, np.nan
    return float(d.mean() / d.std() * np.sqrt(len(d))), float(d.mean() * 12)


def sharpe_se(sharpe_annual, n_months):
    """Approximate standard error of an annualized Sharpe ratio estimated from n monthly returns."""
    years = n_months / 12
    return float(np.sqrt((1 + 0.5 * sharpe_annual ** 2) / years))


def deflated_sharpe(excess, trials):
    """Probability that the true (monthly) Sharpe ratio exceeds the best one expected by chance
    among `trials` independent variants with true Sharpe zero."""
    e = pd.Series(excess).dropna()
    n = len(e)
    sr = e.mean() / e.std()
    if trials > 1:
        sr0 = np.sqrt(1 / n) * ((1 - EULER) * norm.ppf(1 - 1 / trials) + EULER * norm.ppf(1 - 1 / (trials * np.e)))
    else:
        sr0 = 0.0
    g3, g4 = skew(e), kurtosis(e, fisher=False)
    z = (sr - sr0) * np.sqrt(n - 1) / np.sqrt(1 - g3 * sr + (g4 - 1) / 4 * sr ** 2)
    return float(norm.cdf(z))
