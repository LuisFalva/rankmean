# -*- coding: utf-8 -*-
"""
Publicación mensual (en inglés): la top 10 del mes y el historial real de las anteriores.

    python publish.py            # escribe track/AAAA-MM.md, track/AAAA-MM.png, track/AAAA-MM-frontier.png y agrega a track/picks.csv
    python publish.py --dry-run  # solo imprime el texto y guarda las imágenes como muestra*.png

- Usa los precios de Alpha Vantage (prices_av.csv); deben llegar al cierre del
  mes anterior, si no, no publica.
- track/picks.csv es el registro: cada lista se agrega una vez y no se reescribe.
  El historial se calcula con esas listas ya publicadas, no con el backtest.
- El rendimiento se mide de cierre de mes a cierre de mes, con peso igual.
- El .md es para newsletter; el .png (1080×1350) para redes como LinkedIn.
"""

import os
import sys
import textwrap
from datetime import date

import pandas as pd

import brand
import frontier
from brand import DISCLAIMER, month
from fetch_data import SYMBOLS
from model1 import backtest, load_prices, load_rf, sharpe, sortino, top_picks

MIN_MONTHS_RATIOS = 12  # Sharpe y Sortino con menos meses no dicen nada

TRACK = "track"
PICKS = os.path.join(TRACK, "picks.csv")
METHOD = ("Each month the universe is ranked by up capture if the prior month rose, or by down capture if it fell "
          "(expanding medians, using past data only). Returns run month-end to month-end, equal-weighted, "
          "dividends included, before transaction costs.")
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV"]

# Nombre comercial actual de cada símbolo de Alpha Vantage.
NAMES = {
    "ACWX": "iShares MSCI ACWI ex U.S.", "HDB": "HDFC Bank", "NTES": "NetEase", "BAP": "Credicorp",
    "NVO": "Novo Nordisk", "ACN": "Accenture", "KYCCF": "Keyence", "MELI": "MercadoLibre", "EADSY": "Airbus",
    "TSM": "TSMC", "ASML": "ASML", "ABEV": "Ambev", "BAX": "Baxter", "PPRUY": "Kering", "LVMUY": "LVMH",
    "ADDYY": "Adidas", "NSRGY": "Nestlé", "UBSFY": "Ubisoft", "ITUB": "Itaú Unibanco", "BRFS": "BRF",
    "CHKP": "Check Point Software", "AZN": "AstraZeneca", "BBD": "Bradesco", "UL": "Unilever",
    "PALL": "abrdn Physical Palladium", "GLD": "SPDR Gold Shares", "BAYRY": "Bayer",
    "DEO": "Diageo", "VCISY": "Vinci", "RIO": "Rio Tinto", "LRLCY": "L'Oréal", "NVS": "Novartis", "SNY": "Sanofi",
    "GSK": "GSK", "RY": "Royal Bank of Canada", "TTM": "Tata Motors", "IBDRY": "Iberdrola", "SAP": "SAP",
    "BIDU": "Baidu", "EWL": "iShares MSCI Switzerland", "EEM": "iShares MSCI Emerging Markets",
    "BRK-B": "Berkshire Hathaway", "CRH": "CRH", "VALE": "Vale", "EWM": "iShares MSCI Malaysia",
    "EWS": "iShares MSCI Singapore", "EWH": "iShares MSCI Hong Kong", "EWZ": "iShares MSCI Brazil",
    "EWA": "iShares MSCI Australia", "TM": "Toyota", "EWN": "iShares MSCI Netherlands", "EWC": "iShares MSCI Canada",
    "SLV": "iShares Silver Trust", "EWY": "iShares MSCI South Korea", "EWG": "iShares MSCI Germany",
    "EWQ": "iShares MSCI France", "EZA": "iShares MSCI South Africa", "VGK": "Vanguard FTSE Europe",
    "ECH": "iShares MSCI Chile", "EWT": "iShares MSCI Taiwan", "SIEGY": "Siemens", "SONY": "Sony",
    "EWJ": "iShares MSCI Japan", "EWU": "iShares MSCI United Kingdom", "EWI": "iShares MSCI Italy",
    "TTE": "TotalEnergies", "EWP": "iShares MSCI Spain", "HMC": "Honda", "SAN": "Banco Santander",
    "TEVA": "Teva", "MUFG": "Mitsubishi UFJ",
}


def pct(x):
    return "{:+.1f}%".format(x * 100).replace("-", "−")


def build():
    """Calcula la lista del mes y el historial real."""
    res = backtest(load_prices(av=True))
    as_of = res["rank_now"].index[-1]
    holding = as_of.to_period("M") + 1  # el mes en que se mantiene la lista
    current = pd.Period(date.today(), "M")
    if holding != current:
        sys.exit("Los precios llegan a {}: falta el cierre del mes anterior. Corre fetch_data.py.".format(as_of.date()))

    log = pd.read_csv(PICKS, parse_dates=["as_of"]) if os.path.exists(PICKS) else pd.DataFrame(columns=["as_of", "rank", "column", "symbol"])
    picks = top_picks(res["rank_now"])
    if (log["as_of"] == as_of).any():
        published = list(log.loc[log["as_of"] == as_of].sort_values("rank")["column"])
        if published != picks:
            sys.exit("La lista de {} ya se publicó y no coincide con la actual; el registro no se reescribe.".format(holding))
    else:
        new = pd.DataFrame({"as_of": as_of, "rank": range(1, len(picks) + 1), "column": picks, "symbol": [SYMBOLS[c] for c in picks]})
        log = pd.concat([log, new], ignore_index=True)

    # Historial real: cada lista publicada contra el mes siguiente.
    stocks, bmk = res["stocks"], res["bmk"]
    rf, _ = load_rf(stocks.index)
    rows = []
    for a, g in log.groupby("as_of"):
        nxt = stocks.index[stocks.index > a]
        if len(nxt) == 0 or (nxt[0].to_period("M") != pd.Timestamp(a).to_period("M") + 1):
            continue  # el mes todavía no termina
        m = nxt[0]
        rows.append({"periodo": m.to_period("M"), "modelo": stocks.loc[m, list(g["column"])].mean(),
                     "benchmark": bmk.loc[m], "universo": stocks.loc[m].mean(), "rf": rf.loc[m]})
    return {
        "as_of": as_of, "holding": holding, "log": log, "n_universe": stocks.shape[1],
        "picks": [(SYMBOLS[c], NAMES.get(SYMBOLS[c], SYMBOLS[c])) for c in picks],
        "hist": pd.DataFrame(rows, columns=["periodo", "modelo", "benchmark", "universo", "rf"]),
        "frontier": frontier.compute(res),
    }


def ratios_of(hist, fn):
    """Sharpe o Sortino de cada columna con la tasa del Tesoro a 3 meses; vacío si hay poco historial."""
    if len(hist) < MIN_MONTHS_RATIOS:
        return []
    rf = pd.Series(hist["rf"].values)
    return ["{:.2f}".format(fn(pd.Series(hist[k].values), rf)).replace("-", "−") for k in ["modelo", "benchmark", "universo"]]


def as_of_text(ts):
    return "{} {}, {}".format(brand.MONTHS[ts.month - 1], ts.day, ts.year)


def render_md(d):
    hist = d["hist"]
    lines = ["# The {} List".format(month(d["holding"])), "",
             "The {} stocks and ETFs that have behaved best against the global market (ACWX) in rising and falling months, "
             "as of the close of {}.".format(len(d["picks"]), as_of_text(d["as_of"])), "",
             "| # | Ticker | Name |", "|---|---|---|"]
    lines += ["| {} | {} | {} |".format(ROMAN[i - 1], s, n) for i, (s, n) in enumerate(d["picks"], 1)]
    lines.append("")
    if hist.empty:
        lines += ["This is the first published list; the track record begins next month.", ""]
    else:
        last = hist.iloc[-1]
        lines += ["## {} in review".format(month(last["periodo"])), "",
                  "Published list **{}** · Global market (ACWX) **{}** · All {} equal-weighted **{}**".format(
                      pct(last["modelo"]), pct(last["benchmark"]), d["n_universe"], pct(last["universo"])), "",
                  "## Track record since the first list", "",
                  "| Month | Published list | ACWX | Universe |", "|---|---|---|---|"]
        lines += ["| {} | {} | {} | {} |".format(month(r["periodo"]), pct(r["modelo"]), pct(r["benchmark"]), pct(r["universo"]))
                  for _, r in hist.iterrows()]
        acc = (1 + hist[["modelo", "benchmark", "universo"]]).prod() - 1
        lines.append("| **Cumulative** | **{}** | **{}** | **{}** |".format(pct(acc["modelo"]), pct(acc["benchmark"]), pct(acc["universo"])))
        for name, fn in [("Sharpe", sharpe), ("Sortino", sortino)]:
            ratios = ratios_of(hist, fn)
            if ratios:
                lines.append("| {} (annualized) | {} | {} | {} |".format(name, *ratios))
        lines.append("")
        if len(hist) < MIN_MONTHS_RATIOS:
            lines += ["Sharpe and Sortino ratios are reported once the record reaches {} months.".format(MIN_MONTHS_RATIOS), ""]
    f = d["frontier"]
    sh = {k: frontier.sharpe_of(f[k], f["rf"]) for k in ["equal", "max_sharpe", "market"]}
    lines += ["## The efficient frontier", "",
              "![Efficient frontier of the list]({}-frontier.png)".format(d["holding"]), "",
              "Over the last {} months, the equal-weighted list carries an expected Sharpe ratio of **{:.2f}**, against **{:.2f}** "
              "for the best possible blend of the same names (maximum Sharpe) and **{:.2f}** for the global market. "
              "Expected returns are drawn from the past: the frontier compares risk and reward, it does not set weights."
              .format(f["months"], sh["equal"], sh["max_sharpe"], sh["market"]).replace("-", "−"), ""]
    lines += ["**Method.** " + METHOD, "", "*{}*".format(DISCLAIMER), ""]
    return "\n".join(lines)


def render_png(d, path):
    """Imagen vertical 1080×1350 para redes: lista, resultado del mes y curva acumulada."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    brand.setup(plt)
    BG, INK, INK2 = brand.IVORY, brand.INK, brand.INK2
    COLORS = {"modelo": brand.NAVY, "benchmark": brand.OXBLOOD, "universo": brand.BRASS}
    LABELS = {"modelo": "Published list", "benchmark": "Global market (ACWX)", "universo": "Universe, equal-weighted"}

    fig = plt.figure(figsize=(7.2, 9), dpi=150, facecolor=BG)
    hist = d["hist"]

    def text(x, y, s, size, color=INK, **kw):
        fig.text(x, y, s, fontsize=size, color=color, **kw)

    def rule(y, x0=0.07, x1=0.93, color=brand.RULE, lw=0.8):
        fig.add_artist(plt.Line2D([x0, x1], [y, y], color=color, lw=lw))

    # Cabecera: doble filete de latón y versalitas espaciadas.
    rule(0.968, color=brand.BRASS_RULE, lw=1.2)
    rule(0.962, color=brand.BRASS_RULE, lw=0.5)
    text(0.5, 0.932, "R  A  N  K  M  E  A  N", 8.5, INK2, ha="center")
    text(0.5, 0.875, "The {} List".format(month(d["holding"])), 27, ha="center", family=brand.DISPLAY)
    text(0.5, 0.838, "The {} names that have behaved best against the global market".format(len(d["picks"])), 10.5, INK2,
         ha="center", style="italic")
    text(0.5, 0.818, "in rising and falling months · as of {}".format(as_of_text(d["as_of"])), 10.5, INK2, ha="center", style="italic")
    rule(0.79)

    # Lista en dos columnas, numerada en romanos.
    top = 0.745
    for i, (sym, name) in enumerate(d["picks"]):
        col, row = divmod(i, 5)
        x, y = 0.09 + col * 0.45, top - row * 0.046
        text(x + 0.045, y, ROMAN[i], 10, brand.BRASS_RULE, ha="right")
        text(x + 0.06, y, sym, 12.5, weight="bold")
        text(x + 0.06, y - 0.019, name if len(name) <= 34 else name[:33] + "…", 9.5, INK2, style="italic")

    rule(0.5)
    fig.add_artist(plt.Line2D([0.5], [0.5], marker="D", ms=4, color=brand.BRASS_RULE, mec=BG, mew=1.5))

    if hist.empty:
        text(0.5, 0.445, "The first list.", 17, ha="center", family=brand.DISPLAY)
        text(0.5, 0.415, "The monthly track record begins with the next letter.", 10.5, INK2, ha="center", style="italic")
        text(0.5, 0.345, "H O W   T H E   L I S T   I S   M A D E", 8.5, INK2, ha="center")
        for i, line in enumerate(textwrap.wrap(METHOD, 70)):
            text(0.5, 0.31 - i * 0.026, line, 10.5, INK, ha="center")
    else:
        last = hist.iloc[-1]
        text(0.5, 0.462, "{} IN REVIEW".format(month(last["periodo"]).upper()), 8.5, INK2, ha="center")
        for j, k in enumerate(["modelo", "benchmark", "universo"]):
            x = 0.2 + j * 0.3
            text(x, 0.405, pct(last[k]), 22, ha="center")  # Didot no tiene + ni −: las cifras van en Baskerville
            fig.add_artist(plt.Line2D([x - 0.05, x + 0.05], [0.39, 0.39], color=COLORS[k], lw=2))
            text(x, 0.372, LABELS[k], 9, INK2, ha="center", style="italic")

        # Curva acumulada desde la primera publicación (empieza en 0%).
        ax = fig.add_axes([0.1, 0.1, 0.64, 0.2], facecolor=BG)
        text(0.5, 0.335, "CUMULATIVE SINCE THE FIRST LIST", 8.5, INK2, ha="center")
        first = hist["periodo"].iloc[0] - 1
        xs = [first] + list(hist["periodo"])
        SHORT = {"modelo": "List", "benchmark": "ACWX", "universo": "Universe"}
        ends = {}
        for k in ["universo", "benchmark", "modelo"]:  # la lista al frente
            ys = [0.0] + list(((1 + hist[k]).cumprod() - 1) * 100)
            ax.plot(range(len(xs)), ys, color=COLORS[k], lw=1.8 if k == "modelo" else 1.3, zorder=3 if k == "modelo" else 2)
            ax.plot(len(xs) - 1, ys[-1], "o", ms=4.5, color=COLORS[k], mec=BG, mew=1.2, zorder=4)
            ends[k] = ys[-1]
        # Etiquetas al final de cada línea, separadas para que no se encimen.
        lo, hi = ax.get_ylim()
        gap = (hi - lo) * 0.09
        placed = []
        for k, y in sorted(ends.items(), key=lambda kv: kv[1]):
            y_lab = max(y, placed[-1] + gap) if placed else y
            placed.append(y_lab)
            ax.annotate("{}  {}".format(pct(y / 100), SHORT[k]), (len(xs) - 1, y), xytext=(len(xs) - 1 + 0.25, y_lab),
                        textcoords="data", va="center", fontsize=9, color=INK, annotation_clip=False)
        ax.axhline(0, color=INK2, lw=0.6, zorder=1)
        ax.set_xticks(range(len(xs)))
        ax.set_xticklabels(["{} ’{:02d}".format(brand.MONTHS_SHORT[p.month - 1], p.year % 100) for p in xs], fontsize=8.5, color=INK2)
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: "{:+.0f}%".format(v).replace("-", "−") if v else "0%"))
        ax.tick_params(axis="y", labelsize=8.5, colors=INK2, length=0)
        ax.tick_params(axis="x", length=0)
        ax.grid(axis="y", color=brand.RULE, lw=0.5)
        for s in ax.spines.values():
            s.set_visible(False)

    rule(0.058)
    text(0.5, 0.035, DISCLAIMER, 7.5, INK2, ha="center", style="italic")
    text(0.5, 0.018, "Returns include dividends, before transaction costs.", 7.5, INK2, ha="center", style="italic")
    fig.savefig(path, facecolor=BG)
    plt.close(fig)


def main():
    dry = "--dry-run" in sys.argv
    d = build()
    text = render_md(d)
    if dry:
        print(text)
        render_png(d, "muestra.png")
        frontier.render_png(d["frontier"], "muestra-frontier.png")
        print("imagen: muestra.png, muestra-frontier.png")
        return
    os.makedirs(TRACK, exist_ok=True)
    out = os.path.join(TRACK, "{}.md".format(d["holding"]))
    if os.path.exists(out):
        print("ya existía", out)
        return
    d["log"].assign(as_of=pd.to_datetime(d["log"]["as_of"]).dt.date).to_csv(PICKS, index=False)
    render_png(d, os.path.join(TRACK, "{}.png".format(d["holding"])))
    frontier.render_png(d["frontier"], os.path.join(TRACK, "{}-frontier.png".format(d["holding"])))
    open(out, "w").write(text)
    print("publicado", out)


if __name__ == "__main__":
    main()
