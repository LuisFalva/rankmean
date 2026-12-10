# -*- coding: utf-8 -*-
"""Métricas contra una librería independiente (empyrical-reloaded)."""
import numpy as np
import pandas as pd
import pytest

empyrical = pytest.importorskip("empyrical")
from model1 import sharpe, sortino, stats


@pytest.mark.parametrize("seed", [0, 1, 2, 3])
def test_metrics_match_empyrical(seed):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2015-01-31", periods=96, freq="ME")
    r = pd.Series(rng.normal(0.008, 0.045, len(idx)), index=idx)
    rf = pd.Series(rng.uniform(0.0, 0.004, len(idx)), index=idx)
    s = stats(r, rf)
    ex = r - rf
    assert s["rend. anualizado"] == pytest.approx(empyrical.annual_return(r, period="monthly"), rel=1e-9)
    assert s["volatilidad anual"] == pytest.approx(empyrical.annual_volatility(r, period="monthly"), rel=1e-9)
    assert s["máx. drawdown"] == pytest.approx(empyrical.max_drawdown(r), rel=1e-9)
    assert s["rend. acumulado"] == pytest.approx(empyrical.cum_returns_final(r), rel=1e-9)
    assert sharpe(r, rf) == pytest.approx(empyrical.sharpe_ratio(ex, risk_free=0, period="monthly"), rel=1e-9)
    assert sortino(r, rf) == pytest.approx(empyrical.sortino_ratio(ex, required_return=0, period="monthly"), rel=1e-9)
