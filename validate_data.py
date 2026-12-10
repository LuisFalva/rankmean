# -*- coding: utf-8 -*-
"""
Compara los precios de Alpha Vantage (cache/) con los de Bloomberg (data.xlsx, Hoja3)
en los meses que se traslapan, serie por serie, con rendimientos mensuales.

    python validate_data.py

Bloomberg trae precios sin dividendos y Alpha Vantage precios ajustados: la diferencia
media esperada es el dividendo mensual (≈ 0-0.5%). Para comparar lo mismo se usa el
cierre ajustado solo por splits de Alpha Vantage cuando el mes no paga dividendo.
Marca las series con correlación < 0.95 o diferencia típica > 1.5 puntos al mes.
"""

import os

import numpy as np
import pandas as pd

from fetch_data import SYMBOLS, CACHE

bbg = pd.read_excel("data.xlsx", "Hoja3", index_col=0)
bbg = bbg.iloc[:-1]  # el último renglón es un mes incompleto
bbg.index = bbg.index.to_period("M")
rows = []
for col, sym in SYMBOLS.items():
    path = os.path.join(CACHE, sym + ".csv")
    if not os.path.exists(path) or not os.path.getsize(path):
        continue
    av = pd.read_csv(path, parse_dates=["timestamp"], index_col="timestamp").sort_index()
    av.index = av.index.to_period("M")
    av = av[~av.index.duplicated(keep="last")]
    r_bbg = bbg[col].pct_change(fill_method=None)
    r_av = av["adjusted close"].pct_change(fill_method=None)
    div_months = av["dividend amount"] > 0
    both = pd.concat([r_bbg.rename("bbg"), r_av.rename("av"), div_months.rename("div")], axis=1).dropna()
    if len(both) < 12:
        rows.append({"serie": col, "símbolo": sym, "meses": len(both)})
        continue
    nodiv = both[~both["div"].astype(bool)]
    diff = (nodiv["av"] - nodiv["bbg"]).abs()
    rows.append({
        "serie": col, "símbolo": sym, "meses": len(both),
        "correlación": both["bbg"].corr(both["av"]),
        "dif. típica (pp)": diff.median() * 100 if len(nodiv) else np.nan,
        "dif. p90 (pp)": diff.quantile(0.9) * 100 if len(nodiv) else np.nan,
        "dividendo medio (pp/mes)": (both["av"] - both["bbg"]).mean() * 100,
    })
rep = pd.DataFrame(rows)
rep["revisar"] = (rep["correlación"] < 0.95) | (rep["dif. típica (pp)"] > 1.5) | rep["correlación"].isna()
pd.set_option("display.width", 200)
print(rep.round(3).to_string(index=False))
print("\n{} de {} series para revisar".format(int(rep["revisar"].sum()), len(rep)))
