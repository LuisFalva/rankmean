# -*- coding: utf-8 -*-
"""
Frontera eficiente (Markowitz) de la lista vigente, para análisis.

    python frontier.py [salida.png]   # por defecto frontera.png

Con los últimos FRONTIER_WINDOW meses estima rendimientos y covarianzas de las
TOP_N acciones de la lista actual y traza la frontera sin cortos. Marca la
cartera con peso igual (la que se publica), la de mínima varianza, la de máximo
Sharpe y el mercado global (ACWX).

Ojo: los rendimientos esperados se estiman con el pasado, y la frontera es muy
sensible a esa estimación. Sirve para comparar riesgo y rendimiento, no para
fijar pesos a ciegas.
"""

import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from model1 import TOP_N, backtest, load_prices, load_rf, top_picks
from fetch_data import SYMBOLS

FRONTIER_WINDOW = 60  # meses


def solve(cov, mu, target=None):
    """Mínima varianza sin cortos; con target, sujeta a ese rendimiento esperado."""
    n = len(mu)
    cons = [{"type": "eq", "fun": lambda w: w.sum() - 1}]
    if target is not None:
        cons.append({"type": "eq", "fun": lambda w: w @ mu - target})
    res = minimize(lambda w: w @ cov @ w, np.full(n, 1 / n), method="SLSQP", bounds=[(0, 1)] * n, constraints=cons)
    return res.x if res.success else None


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "frontera.png"
    res = backtest(load_prices(av=True))
    stocks, bmk = res["stocks"], res["bmk"]
    picks = top_picks(res["rank_now"])
    hist = stocks[picks].tail(FRONTIER_WINDOW).dropna(axis=1, thresh=int(FRONTIER_WINDOW * 0.8)).dropna()
    picks = list(hist.columns)
    rf_series, has_rf = load_rf(stocks.index)
    rf = float(rf_series.tail(FRONTIER_WINDOW).mean() * 12)

    mu = hist.mean().values * 12
    cov = hist.cov().values * 12
    risk = lambda w: float(np.sqrt(w @ cov @ w))

    w_min = solve(cov, mu)
    targets = np.linspace(w_min @ mu, mu.max(), 40)
    frontier = [(risk(w), w @ mu) for w in (solve(cov, mu, t) for t in targets) if w is not None]
    # Máximo Sharpe: el punto de la frontera con mayor (rendimiento - rf) / riesgo.
    sharpe_pts = [((r_ - rf) / s, s, r_) for s, r_ in frontier]
    _, s_max, r_max = max(sharpe_pts)
    w_eq = np.full(len(picks), 1 / len(picks))
    b = bmk.loc[hist.index]

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    INK, INK2, GRID, BG = "#191919", "#666666", "#e6e6e6", "#ffffff"
    plt.rcParams["font.family"] = ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"]
    fig, ax = plt.subplots(figsize=(7.2, 6), dpi=150, facecolor=BG)

    fs, fr = zip(*frontier)
    ax.plot(np.array(fs) * 100, np.array(fr) * 100, color=INK, lw=2, zorder=2)
    for c, s_, r_ in zip(picks, np.sqrt(np.diag(cov)), mu):
        ax.plot(s_ * 100, r_ * 100, "o", ms=6, color="#b3b3b3", mec=BG, mew=1.5, zorder=3)
        ax.annotate(SYMBOLS[c], (s_ * 100, r_ * 100), xytext=(6, 0), textcoords="offset points", va="center", fontsize=7.5, color=INK2)
    points = [
        ("Lista con peso igual", risk(w_eq), w_eq @ mu, "#257de0"),
        ("Mínima varianza", risk(w_min), w_min @ mu, "#00b894"),
        ("Mercado global (ACWX)", b.std() * np.sqrt(12), b.mean() * 12, "#f47230"),
    ]
    for i, (label, s_, r_, color) in enumerate(points):
        ax.plot(s_ * 100, r_ * 100, "o", ms=9, color=color, mec=BG, mew=2, zorder=4)
        # Las tres quedan cerca: la del mercado se etiqueta a la izquierda para no encimarse.
        left = label.startswith("Mercado")
        ax.annotate(label, (s_ * 100, r_ * 100), xytext=(-9 if left else 9, -2), textcoords="offset points", va="center",
                    ha="right" if left else "left", fontsize=8.5, color=INK, weight="bold")
    ax.plot(s_max * 100, r_max * 100, "o", ms=9, mfc=BG, mec=INK, mew=2, zorder=4)
    ax.annotate("Máximo Sharpe", (s_max * 100, r_max * 100), xytext=(9, -2), textcoords="offset points", va="center", fontsize=8.5, color=INK, weight="bold")

    # Margen a la izquierda para la etiqueta del mercado.
    ax.set_xlim(left=min(p[1] for p in points) * 100 - 7)
    ax.set_xlabel("Volatilidad anual (%)", color=INK2, fontsize=9)
    ax.set_ylabel("Rendimiento anual esperado (%)", color=INK2, fontsize=9)
    ax.tick_params(colors=INK2, labelsize=8, length=0)
    ax.grid(color=GRID, lw=0.8)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title("Frontera eficiente de la lista vigente", loc="left", fontsize=13, weight="bold", color=INK, pad=22)
    ax.text(0, 1.02, "Últimos {} meses al {} · sin ventas en corto · tasa libre de riesgo {:.1%}{}".format(
        len(hist), hist.index[-1].date(), rf, "" if has_rf else " (sin datos: 0)"), transform=ax.transAxes, fontsize=8.5, color=INK2)
    fig.tight_layout()
    fig.savefig(out, facecolor=BG)
    print("imagen:", out)

    rows = {"Lista con peso igual": w_eq, "Mínima varianza": w_min}
    print("\nPesos (%):")
    print(pd.DataFrame({k: (v * 100).round(1) for k, v in rows.items()}, index=[SYMBOLS[c] for c in picks]).to_string())
    print("\nSharpe esperado: peso igual {:.2f} · mínima varianza {:.2f} · máximo Sharpe {:.2f}".format(
        (w_eq @ mu - rf) / risk(w_eq), (w_min @ mu - rf) / risk(w_min), (r_max - rf) / s_max))


if __name__ == "__main__":
    main()
