# -*- coding: utf-8 -*-
"""Frontera eficiente contra un optimizador convexo independiente (cvxpy)."""
import numpy as np
import pytest

cp = pytest.importorskip("cvxpy")
import frontier


def problem(seed, n=10):
    rng = np.random.default_rng(seed)
    a = rng.normal(0, 0.06, (60, n))
    cov = np.cov(a, rowvar=False) * 12
    mu = rng.normal(0.08, 0.08, n)
    return mu, cov


def cvx_min_var(cov, mu, target=None):
    w = cp.Variable(len(mu))
    cons = [cp.sum(w) == 1, w >= 0]
    if target is not None:
        cons.append(mu @ w == target)
    cp.Problem(cp.Minimize(cp.quad_form(w, cp.psd_wrap(cov))), cons).solve()
    return w.value


def cvx_max_sharpe(cov, mu, rf):
    # Transformación estándar: y = w / k, con (mu - rf)·y = 1.
    y = cp.Variable(len(mu))
    cp.Problem(cp.Minimize(cp.quad_form(y, cp.psd_wrap(cov))), [(mu - rf) @ y == 1, y >= 0]).solve()
    w = y.value / y.value.sum()
    return w


@pytest.mark.parametrize("seed", range(5))
def test_min_variance_matches_cvxpy(seed):
    mu, cov = problem(seed)
    ours, ref = frontier.solve(cov, mu), cvx_min_var(cov, mu)
    assert ours @ cov @ ours == pytest.approx(ref @ cov @ ref, rel=1e-4)


@pytest.mark.parametrize("seed", range(5))
def test_frontier_points_match_cvxpy(seed):
    mu, cov = problem(seed)
    _, curve = frontier.frontier_curve(cov, mu)
    assert len(curve) >= 40
    for p in curve[::5]:
        ref = cvx_min_var(cov, mu, p["ret"])
        assert p["vol"] ** 2 == pytest.approx(ref @ cov @ ref, rel=1e-3)


@pytest.mark.parametrize("seed", range(5))
def test_max_sharpe_close_to_cvxpy(seed):
    mu, cov = problem(seed)
    rf = 0.03
    if (mu - rf).max() <= 0:
        pytest.skip("ninguna acción supera la tasa libre de riesgo")
    _, curve = frontier.frontier_curve(cov, mu)
    ours = max((p["ret"] - rf) / p["vol"] for p in curve)
    w = cvx_max_sharpe(cov, mu, rf)
    best = (w @ mu - rf) / np.sqrt(w @ cov @ w)
    # La frontera es una malla de puntos: el máximo de la malla queda a menos de 1% del óptimo exacto.
    assert ours <= best + 1e-9
    assert ours == pytest.approx(best, rel=0.01)
