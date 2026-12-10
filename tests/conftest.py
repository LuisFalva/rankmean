# -*- coding: utf-8 -*-
"""Datos sintéticos para las pruebas: no dependen de Alpha Vantage ni de Bloomberg."""
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def synthetic_prices(n_months=120, n_stocks=15, seed=0):
    """Precios mensuales: benchmark en la primera columna y acciones con betas distintas."""
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2010-01-31", periods=n_months, freq="ME")
    bmk = rng.normal(0.007, 0.04, n_months)
    cols = {"BMK": bmk}
    for i in range(n_stocks):
        beta = rng.uniform(0.4, 1.6)
        cols["S{:02d}".format(i)] = 0.002 + beta * bmk + rng.normal(0, 0.03, n_months)
    rets = pd.DataFrame(cols, index=idx)
    return 100 * (1 + rets).cumprod()


@pytest.fixture
def prices():
    return synthetic_prices()
