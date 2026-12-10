# -*- coding: utf-8 -*-
"""
Publicación mensual: la top 10 del mes y el historial real de las anteriores.

    python publish.py            # escribe track/AAAA-MM.md y agrega a track/picks.csv
    python publish.py --dry-run  # solo imprime, no escribe

- Usa los precios de Alpha Vantage (prices_av.csv); deben llegar al cierre del
  mes anterior, si no, no publica.
- track/picks.csv es el registro: cada lista se agrega una vez y no se reescribe.
  El historial se calcula con esas listas ya publicadas, no con el backtest.
- El rendimiento se mide de cierre de mes a cierre de mes, con peso igual.
"""

import os
import sys
from datetime import date

import pandas as pd

from fetch_data import SYMBOLS
from model1 import TOP_N, backtest, load_prices, top_picks

TRACK = "track"
PICKS = os.path.join(TRACK, "picks.csv")
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
DISCLAIMER = ("Contenido educativo. No es una recomendación de inversión ni un servicio de asesoría; "
              "rendimientos pasados no garantizan rendimientos futuros.")


def mes(p):
    return "{} {}".format(MESES[p.month - 1], p.year)


def names():
    """Nombre de cada serie según data.xlsx (si no está, se usa el símbolo)."""
    try:
        h = pd.read_excel("data.xlsx", "Hoja1")
        return {str(t).strip().upper(): str(d).strip().title() for t, d in zip(h["TICKER"], h["DESCRIPCIÓN"])}
    except (OSError, ValueError, KeyError):
        return {}


def pct(x):
    return "{:+.1f}%".format(x * 100)


def main():
    dry = "--dry-run" in sys.argv
    res = backtest(load_prices(av=True))
    as_of = res["rank_now"].index[-1]
    holding = as_of.to_period("M") + 1  # el mes en que se mantiene la lista
    current = pd.Period(date.today(), "M")
    if holding != current:
        sys.exit("Los precios llegan a {}: falta el cierre de {}. Corre fetch_data.py.".format(as_of.date(), mes(current - 1)))

    os.makedirs(TRACK, exist_ok=True)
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
    rows = []
    for a, g in log.groupby("as_of"):
        nxt = stocks.index[stocks.index > a]
        if len(nxt) == 0 or (nxt[0].to_period("M") != pd.Timestamp(a).to_period("M") + 1):
            continue  # el mes todavía no termina
        m = nxt[0]
        rows.append({"mes": mes(m.to_period("M")), "modelo": stocks.loc[m, list(g["column"])].mean(),
                     "benchmark": bmk.loc[m], "universo": stocks.loc[m].mean()})
    hist = pd.DataFrame(rows)

    nm = names()
    lines = ["# rankmean · {}".format(mes(holding)), "",
             "Las {} acciones y ETF con mejor comportamiento frente al mercado global (ACWX) en meses de alza y de baja, "
             "con datos al cierre del {}.".format(len(picks), as_of.date()), "",
             "| # | Símbolo | Nombre |", "|---|---|---|"]
    for i, c in enumerate(picks, 1):
        lines.append("| {} | {} | {} |".format(i, SYMBOLS[c], nm.get(c.upper(), SYMBOLS[c])))
    lines.append("")
    if hist.empty:
        lines += ["Primera lista publicada: el historial empieza el próximo mes.", ""]
    else:
        last = hist.iloc[-1]
        lines += ["## Resultado de {}".format(last["mes"]), "",
                  "Lista publicada: **{}** · Mercado global (ACWX): **{}** · Las {} con peso igual: **{}**".format(
                      pct(last["modelo"]), pct(last["benchmark"]), stocks.shape[1], pct(last["universo"])), "",
                  "## Historial desde la primera publicación", "",
                  "| Mes | Lista publicada | ACWX | Universo |", "|---|---|---|---|"]
        for _, r in hist.iterrows():
            lines.append("| {} | {} | {} | {} |".format(r["mes"], pct(r["modelo"]), pct(r["benchmark"]), pct(r["universo"])))
        acc = (1 + hist[["modelo", "benchmark", "universo"]]).prod() - 1
        lines += ["| **Acumulado** | **{}** | **{}** | **{}** |".format(pct(acc["modelo"]), pct(acc["benchmark"]), pct(acc["universo"])), ""]
    lines += ["**Método:** cada mes se ordena el universo por su *up capture* si el mes anterior fue de alza, o por su *down capture* "
              "si fue de baja (medianas acumuladas, solo con datos pasados). Rendimientos de cierre de mes a cierre de mes, "
              "con dividendos y peso igual, sin costos de transacción.", "",
              "*{}*".format(DISCLAIMER), ""]
    text = "\n".join(lines)

    if dry:
        print(text)
        return
    out = os.path.join(TRACK, "{}.md".format(holding))
    if not os.path.exists(out):
        log.assign(as_of=pd.to_datetime(log["as_of"]).dt.date).to_csv(PICKS, index=False)
        open(out, "w").write(text)
        print("publicado", out)
    else:
        print("ya existía", out)


if __name__ == "__main__":
    main()
