# -*- coding: utf-8 -*-
"""
Efficient frontier (Markowitz) of the current list.

    python frontier.py [output.png]   # static image (frontier.png by default)

Over the last `window` months it estimates returns and covariances for the
current list and for the whole universe, and draws both long-only frontiers. It
marks the equal-weighted portfolio (the published one), minimum variance,
maximum Sharpe and the global market (ACWX).

Note: expected returns are estimated from the past and the frontier is very
sensitive to that estimate. Use it to compare risk and reward, not to set
weights blindly.
"""

import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from fetch_data import SYMBOLS
from capture_model import backtest, load_prices, load_rf, sortino, top_picks

FRONTIER_WINDOW = 60  # months
N_POINTS = 50


def solve(cov, mu, target=None):
    """Long-only minimum variance; with a target, subject to that expected return."""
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
    """Annualized returns and covariances of the columns with enough history."""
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
    # Efficient branch only: return rises with risk.
    pts.sort(key=lambda p: p["vol"])
    out, best = [], -np.inf
    for p in pts:
        if p["ret"] >= best:
            out.append(p)
            best = p["ret"]
    return w_min, out


def compute(res=None, window=FRONTIER_WINDOW):
    """Everything needed to draw the frontier (image or interactive page)."""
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

    # Frontier of the whole universe, over the same months.
    u_hist, u_mu, u_cov = estimate(stocks, list(stocks.columns), window)
    _, u_curve = frontier_curve(u_cov, u_mu)

    b = bmk.loc[hist.index]
    rfm = rf_series.loc[hist.index]

    def sortino_w(w):
        """Annualized Sortino of the portfolio's monthly returns over the same window (same formula as the backtest)."""
        return float(sortino(pd.Series(hist.values @ w, index=hist.index), rfm))

    port = lambda w: {"vol": float(np.sqrt(w @ cov @ w)), "ret": float(w @ mu), "w": [float(x) for x in w], "sortino": sortino_w(w)}
    return {
        "as_of": str(hist.index[-1].date()), "months": len(hist), "window": window,
        "rf": rf, "has_rf": has_rf,
        "symbols": [SYMBOLS[c] for c in picks], "columns": picks,
        "mu": [float(x) for x in mu], "vol": [float(x) for x in np.sqrt(np.diag(cov))],
        "sortino": [float(sortino(hist[c], rfm)) for c in picks],
        "cov": [[float(x) for x in row] for row in cov],
        "curve": [{"vol": p["vol"], "ret": p["ret"], "w": [float(x) for x in p["w"]], "sortino": sortino_w(p["w"])} for p in curve],
        "universe_curve": [{"vol": p["vol"], "ret": p["ret"]} for p in u_curve],
        "universe_size": len(u_hist.columns),
        "universe_points": [{"sym": SYMBOLS[c], "vol": float(v), "ret": float(r)}
                            for c, v, r in zip(u_hist.columns, np.sqrt(np.diag(u_cov)), u_mu)],
        "equal": port(w_eq), "min_var": port(w_min), "max_sharpe": port(w_max),
        "market": {"vol": float(b.std() * np.sqrt(12)), "ret": float(b.mean() * 12), "sortino": float(sortino(b, rfm))},
    }


def sharpe_of(p, rf):
    return (p["ret"] - rf) / p["vol"]


# Theme colors for the SVG: drawn with these placeholder colors, then swapped for the site's CSS
# variables, so the chart follows the page's fonts and light or dark mode.
SVG_THEME = {"#010203": "var(--fg)", "#040506": "var(--muted)", "#070809": "var(--grid)", "#0a0b0c": "var(--faint)",
             "#0d0e0f": "var(--list)", "#101112": "var(--market)", "#131415": "var(--minvar)", "#161718": "var(--surface)"}


def place_labels(fig, ax, items, avoid_points):
    """Place each label at the candidate offset that covers the least: earlier labels, then
    weighted markers and curve points (avoid_points: x, y, weight). items: (text, x, y, style,
    candidates), in priority order; candidates are (dx, dy, ha) offsets in points."""
    renderer = fig.canvas.get_renderer()
    to_px = ax.transData.transform
    pt = fig.dpi / 72
    markers = [(*to_px((x, y)), w) for x, y, w in avoid_points]
    placed = []

    def clashes(bb):
        """How many earlier labels and markers or curve points this box would cover."""
        bb = bb.expanded(1.04, 1.15)
        n = sum(bb.overlaps(o) for o in placed) * 100  # covering a label is worse than touching a line
        n += sum(w for mx, my, w in markers if bb.x0 - 3 * pt <= mx <= bb.x1 + 3 * pt and bb.y0 - 3 * pt <= my <= bb.y1 + 3 * pt)
        return n

    for text, x, y, style, candidates in items:
        best = None
        for dx, dy, ha in candidates:
            ann = ax.annotate(text, (x, y), xytext=(dx, dy), textcoords="offset points", ha=ha, va="center", **style)
            n = clashes(ann.get_window_extent(renderer))
            ann.remove()
            if best is None or n < best[0]:
                best = (n, dx, dy, ha)
            if n == 0:
                break
        _, dx, dy, ha = best
        ann = ax.annotate(text, (x, y), xytext=(dx, dy), textcoords="offset points", ha=ha, va="center", **style)
        placed.append(ann.get_window_extent(renderer))


def draw(d, colors, title=None, footer=True, size=(7.2, 6.6)):
    """The frontier chart. colors: BG, INK, INK2, RULE, STOCK, LIST, MARKET, MINVAR."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import brand
    brand.setup(plt)
    c = colors
    fig, ax = plt.subplots(figsize=size, dpi=150, facecolor=c["BG"])
    ax.set_facecolor(c["BG"])
    pc = lambda pts: (np.array([p["vol"] for p in pts]) * 100, np.array([p["ret"] for p in pts]) * 100)

    ux, uy = pc(d["universe_curve"])
    ax.plot(ux, uy, color=c["INK2"], lw=1, ls=(0, (4, 3)), zorder=2)
    ax.plot(*pc(d["curve"]), color=c["INK"], lw=1.8, zorder=3)
    for s_, r_ in zip(d["vol"], d["mu"]):
        ax.plot(s_ * 100, r_ * 100, "o", ms=5, color=c["STOCK"], mec=c["BG"], mew=1.2, zorder=3)
    points = [("Equal-weighted list", d["equal"], c["LIST"]), ("Minimum variance", d["min_var"], c["MINVAR"]),
              ("Global market (ACWX)", d["market"], c["MARKET"])]
    for _, p, color in points:
        ax.plot(p["vol"] * 100, p["ret"] * 100, "o", ms=8.5, color=color, mec=c["BG"], mew=1.8, zorder=4)
    m = d["max_sharpe"]
    ax.plot(m["vol"] * 100, m["ret"] * 100, "o", ms=8.5, mfc=c["BG"], mec=c["INK"], mew=1.8, zorder=5)

    ax.set_xlim(left=min(p["vol"] for _, p, _ in points) * 100 - 8)
    ax.set_xlabel("Annual volatility (%)", color=c["INK2"], fontsize=9)
    ax.set_ylabel("Expected annual return (%)", color=c["INK2"], fontsize=9)
    ax.tick_params(colors=c["INK2"], labelsize=8.5, length=0)
    ax.grid(color=c["RULE"], lw=0.8)
    for sp in ax.spines.values():
        sp.set_visible(False)
    top = 0.87
    if title:
        fig.text(0.06, 0.93, title, fontsize=15, color=c["INK"], weight="bold")
        fig.text(0.06, 0.888, "Last {} months to {} · long only · risk-free rate {:.1%}{}".format(
            d["months"], d["as_of"], d["rf"], "" if d["has_rf"] else " (no data: 0)"), fontsize=9, color=c["INK2"])
    else:
        top = 0.99
    if footer:
        fig.text(0.5, 0.03, "Expected returns are estimated from the past.", fontsize=7, color=c["INK2"], ha="center")
        fig.text(0.5, 0.013, brand.DISCLAIMER, fontsize=7, color=c["INK2"], ha="center")
    fig.tight_layout(rect=(0.01, 0.05 if footer else 0.0, 0.99, top))

    # Labels last, once the layout is fixed, so overlaps can be measured.
    bold = {"fontsize": 8.5, "color": c["INK"], "weight": "bold"}
    small = {"fontsize": 8, "color": c["INK2"]}
    right, left = [(9, -2, "left"), (-9, -2, "right"), (0, -12, "center"), (0, 12, "center")], \
        [(-9, -2, "right"), (9, -2, "left"), (0, -12, "center"), (0, 12, "center")]
    items = [("Maximum Sharpe", m["vol"] * 100, m["ret"] * 100, bold, right)]
    # The minimum-variance point sits on the curve's start: it chooses before the points beside it.
    order = sorted(points, key=lambda t: {"Minimum variance": 0, "Global market (ACWX)": 1}.get(t[0], 2))
    items += [(label, p["vol"] * 100, p["ret"] * 100, bold, left if label != "Global market (ACWX)" else right)
              if label == "Minimum variance" else
              (label, p["vol"] * 100, p["ret"] * 100, bold, left if "ACWX" in label else right) for label, p, _ in order]
    items.append(("Frontier of all {}".format(d["universe_size"]), ux[-1], uy[-1], small, [(-4, 8, "right"), (-4, -10, "right")]))
    stock_offsets = [(6, 0, "left"), (-6, 0, "right"), (0, 8, "center"), (0, -8, "center"), (6, 7, "left"), (6, -7, "left")]
    right += [(12, -12, "left"), (12, 10, "left"), (-12, -12, "right")]
    left += [(-12, -12, "right"), (-12, 10, "right"), (12, -12, "left")]
    items += [(sym, s_ * 100, r_ * 100, small, stock_offsets) for sym, s_, r_ in zip(d["symbols"], d["vol"], d["mu"])]
    # (x, y, weight): markers matter most, then the list's frontier, then the dashed universe frontier.
    avoid = [(p["vol"] * 100, p["ret"] * 100, 5) for _, p, _ in points] + [(m["vol"] * 100, m["ret"] * 100, 5)]
    avoid += [(s_ * 100, r_ * 100, 5) for s_, r_ in zip(d["vol"], d["mu"])]
    for (xs, ys), w in [(pc(d["curve"]), 1.0), ((ux, uy), 0.25)]:
        fine = np.linspace(0, 1, 80)
        t = np.linspace(0, 1, len(xs))
        avoid += [(a, b, w) for a, b in zip(np.interp(fine, t, xs), np.interp(fine, t, ys))]
    place_labels(fig, ax, items, avoid)
    return fig, plt


def brand_colors():
    import brand
    return {"BG": brand.BG, "INK": brand.INK, "INK2": brand.INK2, "RULE": brand.RULE, "STOCK": brand.STOCK,
            "LIST": brand.NAVY, "MARKET": brand.OXBLOOD, "MINVAR": brand.BRASS}


def render_png(d, path, title="The efficient frontier of this month's list"):
    """The image for sharing and for the record: white background, title and disclaimer."""
    fig, plt = draw(d, brand_colors(), title=title)
    fig.savefig(path, facecolor=fig.get_facecolor())
    plt.close(fig)


def render_svg(d, path, size=(7.2, 5.6)):
    """The chart for the site: no title or footer (the page has them), colors from the page's theme."""
    import io
    import re
    import matplotlib
    keys = ["INK", "INK2", "RULE", "STOCK", "LIST", "MARKET", "MINVAR", "BG"]
    sentinels = ["#010203", "#040506", "#070809", "#0a0b0c", "#0d0e0f", "#101112", "#131415", "#161718"]
    with matplotlib.rc_context({"svg.fonttype": "none", "svg.hashsalt": "rankmean"}):
        fig, plt = draw(d, dict(zip(keys, sentinels)), title=None, footer=False, size=size)
        buf = io.StringIO()
        fig.savefig(buf, format="svg", transparent=True)
        plt.close(fig)
    svg = buf.getvalue()
    svg = svg[svg.index("<svg"):]  # inline-ready: no XML prolog or doctype
    for hexcolor, var in SVG_THEME.items():
        svg = svg.replace(hexcolor, var)
    svg = re.sub(r'<svg([^>]*?) width="[^"]+" height="[^"]+"', r'<svg\1 class="chart" role="img" aria-label="Efficient frontier of the list"', svg, count=1)
    open(path, "w", encoding="utf-8").write(svg)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "frontier.png"
    d = compute()
    render_png(d, out)
    print("imagen:", out)
    print("Expected Sharpe: equal weight {:.2f} · min variance {:.2f} · max Sharpe {:.2f} · ACWX {:.2f}".format(
        *(sharpe_of(d[k], d["rf"]) for k in ["equal", "min_var", "max_sharpe", "market"])))


if __name__ == "__main__":
    main()
