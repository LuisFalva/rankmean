# -*- coding: utf-8 -*-
"""
Publicación mensual: la top 10 del mes y el historial real de las anteriores.

    python publish.py            # escribe track/AAAA-MM.md, track/AAAA-MM.png y agrega a track/picks.csv
    python publish.py --dry-run  # solo imprime el texto y guarda la imagen en muestra.png

- Usa los precios de Alpha Vantage (prices_av.csv); deben llegar al cierre del
  mes anterior, si no, no publica.
- track/picks.csv es el registro: cada lista se agrega una vez y no se reescribe.
  El historial se calcula con esas listas ya publicadas, no con el backtest.
- El rendimiento se mide de cierre de mes a cierre de mes, con peso igual.
- El .md es para newsletter; el .png (1080×1350) para redes como LinkedIn.
"""

import os
import sys
from datetime import date

import pandas as pd

from fetch_data import SYMBOLS
import frontier
from model1 import backtest, load_prices, load_rf, sharpe, sortino, top_picks

MIN_MONTHS_RATIOS = 12  # Sharpe y Sortino con menos meses no dicen nada

TRACK = "track"
PICKS = os.path.join(TRACK, "picks.csv")
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
MESES_CORTOS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
DISCLAIMER = ("Contenido educativo. No es una recomendación de inversión ni un servicio de asesoría; "
              "rendimientos pasados no garantizan rendimientos futuros.")
METODO = ("Cada mes se ordena el universo por su up capture si el mes anterior fue de alza, o por su down capture "
          "si fue de baja (medianas acumuladas, solo con datos pasados). Rendimientos de cierre de mes a cierre de mes, "
          "con dividendos y peso igual, sin costos de transacción.")

# Nombre comercial actual de cada símbolo de Alpha Vantage.
NAMES = {
    "ACWX": "iShares MSCI ACWI ex U.S.", "HDB": "HDFC Bank", "NTES": "NetEase", "BAP": "Credicorp",
    "NVO": "Novo Nordisk", "ACN": "Accenture", "KYCCF": "Keyence", "MELI": "MercadoLibre", "EADSY": "Airbus",
    "TSM": "TSMC", "ASML": "ASML", "ABEV": "Ambev", "BAX": "Baxter", "PPRUY": "Kering", "LVMUY": "LVMH",
    "ADDYY": "Adidas", "NSRGY": "Nestlé", "UBSFY": "Ubisoft", "ITUB": "Itaú Unibanco", "BRFS": "BRF",
    "CHKP": "Check Point Software", "AZN": "AstraZeneca", "BBD": "Bradesco", "UL": "Unilever",
    "PALL": "abrdn Physical Palladium (ETF de paladio)", "GLD": "SPDR Gold Shares (ETF de oro)", "BAYRY": "Bayer",
    "DEO": "Diageo", "VCISY": "Vinci", "RIO": "Rio Tinto", "LRLCY": "L'Oréal", "NVS": "Novartis", "SNY": "Sanofi",
    "GSK": "GSK", "RY": "Royal Bank of Canada", "TTM": "Tata Motors", "IBDRY": "Iberdrola", "SAP": "SAP",
    "BIDU": "Baidu", "EWL": "iShares MSCI Suiza", "EEM": "iShares MSCI Mercados Emergentes",
    "BRK-B": "Berkshire Hathaway", "CRH": "CRH", "VALE": "Vale", "EWM": "iShares MSCI Malasia",
    "EWS": "iShares MSCI Singapur", "EWH": "iShares MSCI Hong Kong", "EWZ": "iShares MSCI Brasil",
    "EWA": "iShares MSCI Australia", "TM": "Toyota", "EWN": "iShares MSCI Países Bajos", "EWC": "iShares MSCI Canadá",
    "SLV": "iShares Silver Trust (ETF de plata)", "EWY": "iShares MSCI Corea del Sur", "EWG": "iShares MSCI Alemania",
    "EWQ": "iShares MSCI Francia", "EZA": "iShares MSCI Sudáfrica", "VGK": "Vanguard FTSE Europe",
    "ECH": "iShares MSCI Chile", "EWT": "iShares MSCI Taiwán", "SIEGY": "Siemens", "SONY": "Sony",
    "EWJ": "iShares MSCI Japón", "EWU": "iShares MSCI Reino Unido", "EWI": "iShares MSCI Italia",
    "TTE": "TotalEnergies", "EWP": "iShares MSCI España", "HMC": "Honda", "SAN": "Banco Santander",
    "TEVA": "Teva", "MUFG": "Mitsubishi UFJ",
}


def mes(p):
    return "{} {}".format(MESES[p.month - 1], p.year)


def pct(x):
    return "{:+.1f}%".format(x * 100).replace("-", "−")


def build():
    """Calcula la lista del mes y el historial real. Devuelve None si faltan precios."""
    res = backtest(load_prices(av=True))
    as_of = res["rank_now"].index[-1]
    holding = as_of.to_period("M") + 1  # el mes en que se mantiene la lista
    current = pd.Period(date.today(), "M")
    if holding != current:
        sys.exit("Los precios llegan a {}: falta el cierre de {}. Corre fetch_data.py.".format(as_of.date(), mes(current - 1)))

    log = pd.read_csv(PICKS, parse_dates=["as_of"]) if os.path.exists(PICKS) else pd.DataFrame(columns=["as_of", "rank", "column", "symbol"])
    picks = top_picks(res["rank_now"])
    if (log["as_of"] == as_of).any():
        published = list(log.loc[log["as_of"] == as_of].sort_values("rank")["column"])
        if published != picks:
            sys.exit("La lista de {} ya se publicó y no coincide con la actual; el registro no se reescribe.".format(mes(holding)))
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


def render_md(d):
    hist = d["hist"]
    lines = ["# rankmean · {}".format(mes(d["holding"])), "",
             "Las {} acciones y ETF con mejor comportamiento frente al mercado global (ACWX) en meses de alza y de baja, "
             "con datos al cierre del {}.".format(len(d["picks"]), d["as_of"].date()), "",
             "| # | Símbolo | Nombre |", "|---|---|---|"]
    lines += ["| {} | {} | {} |".format(i, s, n) for i, (s, n) in enumerate(d["picks"], 1)]
    lines.append("")
    if hist.empty:
        lines += ["Primera lista publicada: el historial empieza el próximo mes.", ""]
    else:
        last = hist.iloc[-1]
        lines += ["## Resultado de {}".format(mes(last["periodo"])), "",
                  "Lista publicada: **{}** · Mercado global (ACWX): **{}** · Las {} con peso igual: **{}**".format(
                      pct(last["modelo"]), pct(last["benchmark"]), d["n_universe"], pct(last["universo"])), "",
                  "## Historial desde la primera publicación", "",
                  "| Mes | Lista publicada | ACWX | Universo |", "|---|---|---|---|"]
        lines += ["| {} | {} | {} | {} |".format(mes(r["periodo"]), pct(r["modelo"]), pct(r["benchmark"]), pct(r["universo"]))
                  for _, r in hist.iterrows()]
        acc = (1 + hist[["modelo", "benchmark", "universo"]]).prod() - 1
        lines.append("| **Acumulado** | **{}** | **{}** | **{}** |".format(pct(acc["modelo"]), pct(acc["benchmark"]), pct(acc["universo"])))
        for name, fn in [("Sharpe", sharpe), ("Sortino", sortino)]:
            ratios = ratios_of(hist, fn)
            if ratios:
                lines.append("| {} (anualizado) | {} | {} | {} |".format(name, *ratios))
        lines.append("")
        if len(hist) < MIN_MONTHS_RATIOS:
            lines += ["Sharpe y Sortino se muestran a partir de {} meses de historial.".format(MIN_MONTHS_RATIOS), ""]
    f = d["frontier"]
    sh = {k: frontier.sharpe_of(f[k], f["rf"]) for k in ["equal", "max_sharpe", "market"]}
    lines += ["## Frontera eficiente", "",
              "![Frontera eficiente de la lista]({}-frontera.png)".format(d["holding"]), "",
              "Con los últimos {} meses, la lista con peso igual tiene un Sharpe esperado de **{:.2f}**, contra **{:.2f}** "
              "de la mejor combinación posible de las mismas acciones (máximo Sharpe) y **{:.2f}** del mercado global. "
              "Los rendimientos esperados salen del pasado: la frontera sirve para comparar riesgo y rendimiento, "
              "no para fijar pesos.".format(f["months"], sh["equal"], sh["max_sharpe"], sh["market"]).replace("-", "−"), ""]
    lines += ["**Método:** " + METODO, "", "*{}*".format(DISCLAIMER), ""]
    return "\n".join(lines)


def render_png(d, path):
    """Imagen vertical 1080×1350 para redes: lista, resultado del mes y curva acumulada."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    INK, INK2, GRID, BG = "#191919", "#666666", "#e6e6e6", "#ffffff"
    COLORS = {"modelo": "#257de0", "benchmark": "#f47230", "universo": "#00b894"}  # paleta validada (3 series)
    LABELS = {"modelo": "Lista publicada", "benchmark": "Mercado global (ACWX)", "universo": "Universo con peso igual"}
    plt.rcParams["font.family"] = ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"]

    fig = plt.figure(figsize=(7.2, 9), dpi=150, facecolor=BG)
    hist = d["hist"]

    def text(x, y, s, size, color=INK, weight="normal", **kw):
        fig.text(x, y, s, fontsize=size, color=color, weight=weight, **kw)

    text(0.07, 0.945, "RANKMEAN", 9, INK2, "bold")
    text(0.07, 0.905, "La lista de {}".format(mes(d["holding"])), 22, weight="bold")
    text(0.07, 0.872, "Las {} acciones y ETF que mejor se comportan frente al mercado global".format(len(d["picks"])), 10, INK2)
    text(0.07, 0.852, "en alzas y en bajas · datos al cierre del {} de {} de {}".format(
        d["as_of"].day, MESES[d["as_of"].month - 1], d["as_of"].year), 10, INK2)

    # Lista en dos columnas.
    top = 0.80
    for i, (sym, name) in enumerate(d["picks"]):
        col, row = divmod(i, 5)
        x, y = 0.07 + col * 0.45, top - row * 0.045
        text(x + 0.025, y, str(i + 1), 10, INK2, ha="right")
        text(x + 0.04, y, sym, 11, weight="bold")
        text(x + 0.04, y - 0.018, name if len(name) <= 34 else name[:33] + "…", 8.5, INK2)

    fig.add_artist(plt.Line2D([0.07, 0.93], [0.555, 0.555], color=GRID, lw=1))

    if hist.empty:
        text(0.07, 0.50, "Primera lista publicada.", 14, weight="bold")
        text(0.07, 0.47, "El historial mes a mes empieza con la próxima publicación.", 10, INK2)
        # La primera edición explica el método en el espacio del historial.
        import textwrap
        text(0.07, 0.39, "Cómo se arma la lista", 11, weight="bold")
        for i, line in enumerate(textwrap.wrap(METODO, 78)):
            text(0.07, 0.355 - i * 0.026, line, 10, INK2)
    else:
        last = hist.iloc[-1]
        text(0.07, 0.515, "Resultado de {}".format(mes(last["periodo"])), 11, weight="bold")
        for j, k in enumerate(["modelo", "benchmark", "universo"]):
            x = 0.07 + j * 0.30
            text(x, 0.462, pct(last[k]), 20, weight="bold")
            fig.add_artist(plt.Line2D([x, x + 0.03], [0.447, 0.447], color=COLORS[k], lw=3, solid_capstyle="round"))
            text(x + 0.04, 0.441, LABELS[k], 8.5, INK2)

        # Curva acumulada desde la primera publicación (empieza en 0%).
        ax = fig.add_axes([0.07, 0.12, 0.66, 0.26], facecolor=BG)
        first = hist["periodo"].iloc[0] - 1
        xs = [first] + list(hist["periodo"])
        SHORT = {"modelo": "Lista", "benchmark": "ACWX", "universo": "Universo"}
        ends = {}
        for k in ["universo", "benchmark", "modelo"]:  # la lista al frente
            ys = [0.0] + list(((1 + hist[k]).cumprod() - 1) * 100)
            ax.plot(range(len(xs)), ys, color=COLORS[k], lw=2, solid_capstyle="round", zorder=3 if k == "modelo" else 2)
            ax.plot(len(xs) - 1, ys[-1], "o", ms=5, color=COLORS[k], mec=BG, mew=1.5, zorder=4)
            ends[k] = ys[-1]
        # Etiquetas al final de cada línea, separadas para que no se encimen.
        lo, hi = ax.get_ylim()
        gap = (hi - lo) * 0.075
        placed = []
        for k, y in sorted(ends.items(), key=lambda kv: kv[1]):
            y_lab = max(y, placed[-1] + gap) if placed else y
            placed.append(y_lab)
            ax.annotate("{}  {}".format(pct(y / 100), SHORT[k]), (len(xs) - 1, y), xytext=(len(xs) - 1 + 0.25, y_lab),
                        textcoords="data", va="center", fontsize=8.5, color=INK, annotation_clip=False)
        ax.axhline(0, color=INK2, lw=0.8, zorder=1)
        ax.set_xticks(range(len(xs)))
        ax.set_xticklabels(["{} {:02d}".format(MESES_CORTOS[p.month - 1], p.year % 100) for p in xs], fontsize=8, color=INK2)
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: "{:+.0f}%".format(v).replace("-", "−") if v else "0%"))
        ax.tick_params(axis="y", labelsize=8, colors=INK2, length=0)
        ax.tick_params(axis="x", length=0)
        ax.grid(axis="y", color=GRID, lw=0.8)
        for s in ax.spines.values():
            s.set_visible(False)
        text(0.07, 0.40, "Acumulado desde la primera publicación", 11, weight="bold")
        # El separador de la leyenda se repite junto a cada línea: la identidad nunca depende solo del color.

    text(0.07, 0.045, DISCLAIMER, 7, INK2, wrap=True)
    text(0.07, 0.025, "Rendimientos con dividendos, sin costos de transacción.", 7, INK2)
    fig.savefig(path, facecolor=BG)
    plt.close(fig)


def main():
    dry = "--dry-run" in sys.argv
    d = build()
    text = render_md(d)
    if dry:
        print(text)
        render_png(d, "muestra.png")
        frontier.render_png(d["frontier"], "muestra-frontera.png")
        print("imagen: muestra.png, muestra-frontera.png")
        return
    os.makedirs(TRACK, exist_ok=True)
    out = os.path.join(TRACK, "{}.md".format(d["holding"]))
    if os.path.exists(out):
        print("ya existía", out)
        return
    d["log"].assign(as_of=pd.to_datetime(d["log"]["as_of"]).dt.date).to_csv(PICKS, index=False)
    render_png(d, os.path.join(TRACK, "{}.png".format(d["holding"])))
    frontier.render_png(d["frontier"], os.path.join(TRACK, "{}-frontera.png".format(d["holding"])))
    open(out, "w").write(text)
    print("publicado", out)


if __name__ == "__main__":
    main()
