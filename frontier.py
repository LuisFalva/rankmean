# -*- coding: utf-8 -*-
"""
Frontera eficiente (Markowitz) de la lista vigente.

    python frontier.py [salida.png]   # imagen estática (por defecto frontera.png)

Con los últimos `window` meses estima rendimientos y covarianzas de la lista
actual y del universo completo, y traza ambas fronteras sin cortos. Marca la
cartera con peso igual (la que se publica), la de mínima varianza, la de máximo
Sharpe y el mercado global (ACWX).

Ojo: los rendimientos esperados se estiman con el pasado y la frontera es muy
sensible a esa estimación. Sirve para comparar riesgo y rendimiento, no para
fijar pesos a ciegas.
"""

import sys

import numpy as np
from scipy.optimize import minimize

from fetch_data import SYMBOLS
from model1 import backtest, load_prices, load_rf, top_picks

FRONTIER_WINDOW = 60  # meses
N_POINTS = 50


def solve(cov, mu, target=None):
    """Mínima varianza sin cortos; con target, sujeta a ese rendimiento esperado."""
    n = len(mu)
    cons = [{"type": "eq", "fun": lambda w: w.sum() - 1}]
    if target is not None:
        cons.append({"type": "eq", "fun": lambda w: w @ mu - target})
    res = minimize(lambda w: w @ cov @ w, np.full(n, 1 / n), method="SLSQP", bounds=[(0, 1)] * n,
                   constraints=cons, options={"maxiter": 500, "ftol": 1e-12})
    if not res.success:
        return None
    w = np.clip(res.x, 0, None)
    return w / w.sum()


def estimate(stocks, cols, window):
    """Rendimientos y covarianzas anualizados de las columnas con historia suficiente."""
    hist = stocks[cols].tail(window)
    hist = hist.dropna(axis=1, thresh=int(window * 0.8)).dropna()
    return hist, hist.mean().values * 12, hist.cov().values * 12


def frontier_curve(cov, mu):
    w_min = solve(cov, mu)
    pts = []
    for t in np.linspace(w_min @ mu, mu.max(), N_POINTS):
        w = solve(cov, mu, t)
        if w is not None:
            pts.append({"vol": float(np.sqrt(w @ cov @ w)), "ret": float(w @ mu), "w": w})
    # Solo la rama eficiente: rendimiento creciente con el riesgo.
    pts.sort(key=lambda p: p["vol"])
    out, best = [], -np.inf
    for p in pts:
        if p["ret"] >= best:
            out.append(p)
            best = p["ret"]
    return w_min, out


def compute(res=None, window=FRONTIER_WINDOW):
    """Todo lo necesario para dibujar la frontera (imagen o página interactiva)."""
    res = res or backtest(load_prices(av=True))
    stocks, bmk = res["stocks"], res["bmk"]
    picks = top_picks(res["rank_now"])
    hist, mu, cov = estimate(stocks, picks, window)
    picks = list(hist.columns)
    rf_series, has_rf = load_rf(stocks.index)
    rf = float(rf_series.loc[hist.index].mean() * 12)

    w_min, curve = frontier_curve(cov, mu)
    k = int(np.argmax([(p["ret"] - rf) / p["vol"] for p in curve]))
    w_max = curve[k]["w"]
    w_eq = np.full(len(picks), 1 / len(picks))

    # Frontera del universo completo, con los mismos meses.
    u_hist, u_mu, u_cov = estimate(stocks, list(stocks.columns), window)
    _, u_curve = frontier_curve(u_cov, u_mu)

    b = bmk.loc[hist.index]
    port = lambda w: {"vol": float(np.sqrt(w @ cov @ w)), "ret": float(w @ mu), "w": [float(x) for x in w]}
    return {
        "as_of": str(hist.index[-1].date()), "months": len(hist), "window": window,
        "rf": rf, "has_rf": has_rf,
        "symbols": [SYMBOLS[c] for c in picks], "columns": picks,
        "mu": [float(x) for x in mu], "vol": [float(x) for x in np.sqrt(np.diag(cov))],
        "cov": [[float(x) for x in row] for row in cov],
        "curve": [{"vol": p["vol"], "ret": p["ret"], "w": [float(x) for x in p["w"]]} for p in curve],
        "universe_curve": [{"vol": p["vol"], "ret": p["ret"]} for p in u_curve],
        "universe_size": len(u_hist.columns),
        "universe_points": [{"sym": SYMBOLS[c], "vol": float(v), "ret": float(r)}
                            for c, v, r in zip(u_hist.columns, np.sqrt(np.diag(u_cov)), u_mu)],
        "equal": port(w_eq), "min_var": port(w_min), "max_sharpe": port(w_max),
        "market": {"vol": float(b.std() * np.sqrt(12)), "ret": float(b.mean() * 12)},
    }


def sharpe_of(p, rf):
    return (p["ret"] - rf) / p["vol"]


def render_png(d, path, title="The Efficient Frontier"):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import brand
    brand.setup(plt)
    BG, INK, INK2 = brand.IVORY, brand.INK, brand.INK2
    fig, ax = plt.subplots(figsize=(7.2, 6.6), dpi=150, facecolor=BG)
    ax.set_facecolor(BG)
    pc = lambda pts: (np.array([p["vol"] for p in pts]) * 100, np.array([p["ret"] for p in pts]) * 100)

    ux, uy = pc(d["universe_curve"])
    ax.plot(ux, uy, color=INK2, lw=1, ls=(0, (4, 3)), zorder=2)
    ax.annotate("Frontier of all {}".format(d["universe_size"]), (ux[-1], uy[-1]), xytext=(-4, 8), textcoords="offset points",
                ha="right", fontsize=8.5, color=INK2, style="italic")
    ax.plot(*pc(d["curve"]), color=INK, lw=1.8, zorder=3)
    for sym, s_, r_ in zip(d["symbols"], d["vol"], d["mu"]):
        ax.plot(s_ * 100, r_ * 100, "o", ms=5, color=brand.STOCK, mec=BG, mew=1.2, zorder=3)
        ax.annotate(sym, (s_ * 100, r_ * 100), xytext=(6, 0), textcoords="offset points", va="center", fontsize=8, color=INK2)
    points = [
        ("Equal-weighted list", d["equal"], brand.NAVY, False),
        ("Minimum variance", d["min_var"], brand.BRASS, False),
        ("Global market (ACWX)", d["market"], brand.OXBLOOD, True),
    ]
    for label, p, color, left in points:
        ax.plot(p["vol"] * 100, p["ret"] * 100, "o", ms=8.5, color=color, mec=BG, mew=1.8, zorder=4)
        ax.annotate(label, (p["vol"] * 100, p["ret"] * 100), xytext=(-9 if left else 9, -2), textcoords="offset points",
                    va="center", ha="right" if left else "left", fontsize=9.5, color=INK)
    m = d["max_sharpe"]
    ax.plot(m["vol"] * 100, m["ret"] * 100, "o", ms=8.5, mfc=BG, mec=INK, mew=1.8, zorder=5)
    ax.annotate("Maximum Sharpe", (m["vol"] * 100, m["ret"] * 100), xytext=(9, -2), textcoords="offset points",
                va="center", fontsize=9.5, color=INK)

    ax.set_xlim(left=min(p["vol"] for _, p, _, _ in points) * 100 - 8)
    ax.set_xlabel("Annual volatility (%)", color=INK2, fontsize=9.5, style="italic")
    ax.set_ylabel("Expected annual return (%)", color=INK2, fontsize=9.5, style="italic")
    ax.tick_params(colors=INK2, labelsize=8.5, length=0)
    ax.grid(color=brand.RULE, lw=0.5)
    for sp in ax.spines.values():
        sp.set_visible(False)
    fig.add_artist(plt.Line2D([0.06, 0.94], [0.975, 0.975], color=brand.BRASS_RULE, lw=1.1))
    fig.add_artist(plt.Line2D([0.06, 0.94], [0.969, 0.969], color=brand.BRASS_RULE, lw=0.45))
    fig.text(0.06, 0.92, title, fontsize=20, color=INK, family=brand.DISPLAY)
    fig.text(0.06, 0.888, "Last {} months to {} · long only · risk-free rate {:.1%}{}".format(
        d["months"], d["as_of"], d["rf"], "" if d["has_rf"] else " (no data: 0)"), fontsize=9.5, color=INK2, style="italic")
    fig.text(0.5, 0.018, "Expected returns are estimated from the past. " + brand.DISCLAIMER, fontsize=7, color=INK2,
             ha="center", style="italic")
    fig.tight_layout(rect=(0.01, 0.035, 0.99, 0.87))
    fig.savefig(path, facecolor=BG)
    plt.close(fig)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "frontier.png"
    d = compute()
    render_png(d, out)
    print("imagen:", out)
    print("Expected Sharpe: equal weight {:.2f} · min variance {:.2f} · max Sharpe {:.2f} · ACWX {:.2f}".format(
        *(sharpe_of(d[k], d["rf"]) for k in ["equal", "min_var", "max_sharpe", "market"])))


if __name__ == "__main__":
    main()
