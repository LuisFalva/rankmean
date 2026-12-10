# -*- coding: utf-8 -*-
"""
Created on Tue Jan 21 09:55:19 2020

@author: s4661708

Ranking de acciones por up/down capture contra el benchmark (MXWDU) y
backtest mensual de las TOP_N mejores, sin usar información del futuro:

- El capture de cada acción es la mediana acumulada de (rend. acción / rend.
  benchmark) en los meses de alza (up) o de baja (down) del benchmark.
- Al cierre del mes t-1 se ordenan las acciones con lo conocido hasta t-1:
  si t-1 fue de alza, por up capture (mayor = mejor); si fue de baja, por
  down capture (menor = mejor). Se compran las TOP_N y se mantienen en t.

    python model1.py        # datos originales (data.xlsx)
    python model1.py --av   # precios de Alpha Vantage (fetch_data.py)
"""

import sys

import numpy as np
import pandas as pd

TOP_N = 10
EST_WINDOW = 24  # meses de historia antes de empezar a invertir


def load_prices(av):
    if av:
        # Precios ajustados de Alpha Vantage hasta hoy (generar con fetch_data.py).
        monthly = pd.read_csv("prices_av.csv", index_col=0, parse_dates=True)
    else:
        # Datos originales de Bloomberg (2007-2020, sin dividendos).
        monthly = pd.read_excel("data.xlsx", "Hoja3", index_col=0)
    # El último renglón puede ser un mes incompleto (p. ej. 2020-01-16): se descarta.
    last = monthly.index[-1]
    if (last + pd.offsets.BMonthEnd(0) - last).days > 3:
        monthly = monthly.iloc[:-1]
    # El backtest empieza cuando hay datos del benchmark (ACWX cotiza desde 2008).
    return monthly.loc[monthly.iloc[:, 0].first_valid_index():]


def backtest(monthly, top_n=TOP_N, est_window=EST_WINDOW):
    # Algunas series empiezan después o dejan de cotizar: sus meses sin precio quedan en NaN.
    returns = monthly.pct_change(fill_method=None).iloc[1:]
    bmk = returns.iloc[:, 0]
    stocks = returns.iloc[:, 1:]

    up = bmk > 0
    down = bmk < 0  # con rendimiento 0 la razón no está definida: no cuenta en ninguno

    ratio = stocks.div(bmk, axis=0)
    # expanding() ignora los NaN: cada mes lleva la mediana de los meses up (o down) vistos hasta ahí.
    up_capt = ratio.where(up, axis=0).expanding().median()      # mayor = mejor
    down_capt = ratio.where(down, axis=0).expanding().median()  # menor = mejor

    rank_up = up_capt.rank(axis=1, ascending=False, method="first")
    rank_down = down_capt.rank(axis=1, ascending=True, method="first")
    rank_now = rank_up.where(up, rank_down, axis=0)

    # Ranking calculado al cierre de t-1 → cartera que se mantiene durante t.
    selected = rank_now.shift(1) <= top_n

    port = stocks.where(selected).mean(axis=1).iloc[est_window:]
    return {
        "stocks": stocks,
        "bmk": bmk,
        "rank_now": rank_now,
        "port": port,
        "bench": bmk.loc[port.index],
        # Todo el universo con peso igual: separa el valor del ranking del valor del universo elegido.
        "universe": stocks.mean(axis=1).loc[port.index],
    }


def top_picks(rank_now, top_n=TOP_N):
    """Las top_n del último cierre de mes (las que se mantienen el mes siguiente)."""
    return list(rank_now.iloc[-1].dropna().sort_values().index[:top_n])


def stats(r):
    growth = (1 + r).cumprod()
    years = len(r) / 12
    return pd.Series({
        "rend. acumulado": growth.iloc[-1] - 1,
        "rend. anualizado": growth.iloc[-1] ** (1 / years) - 1,
        "volatilidad anual": r.std() * np.sqrt(12),
        "máx. drawdown": (growth / growth.cummax() - 1).min(),
    })


def main():
    res = backtest(load_prices(av="--av" in sys.argv))
    port, bench, universe = res["port"], res["bench"], res["universe"]
    summary = pd.DataFrame({"modelo top {}".format(TOP_N): stats(port), "benchmark": stats(bench), "universo (peso igual)": stats(universe)})
    print("Backtest {} a {} ({} meses)".format(port.index[0].date(), port.index[-1].date(), len(port)))
    print(summary.round(3).to_string())
    print("meses en que el modelo le gana al benchmark: {:.0%} / al universo: {:.0%}".format((port > bench).mean(), (port > universe).mean()))
    print("\nTop {} para el siguiente mes (ranking al {}):".format(TOP_N, res["rank_now"].index[-1].date()))
    print(", ".join(top_picks(res["rank_now"])))


if __name__ == "__main__":
    main()
