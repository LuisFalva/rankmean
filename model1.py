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

import os
import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize

TOP_N = 10
EST_WINDOW = 24  # meses de historia antes de empezar a invertir
COV_WINDOW = 36  # meses para estimar covarianzas (variante de mínima varianza)
MAX_WEIGHT = 0.25  # tope por posición en la variante de mínima varianza
RF_PATH = os.path.join("cache", "TREASURY_3M.csv")
PRICES = os.environ.get("RANKMEAN_PRICES", "prices_av.csv")  # otra ruta solo para pruebas


def load_prices(av):
    if av:
        # Precios ajustados de Alpha Vantage hasta hoy (generar con fetch_data.py).
        monthly = pd.read_csv(PRICES, index_col=0, parse_dates=True)
    else:
        # Datos originales de Bloomberg (2007-2020, sin dividendos).
        monthly = pd.read_excel("data.xlsx", "Hoja3", index_col=0)
    # El último renglón puede ser un mes incompleto (p. ej. 2020-01-16): se descarta.
    last = monthly.index[-1]
    if (last + pd.offsets.BMonthEnd(0) - last).days > 3:
        monthly = monthly.iloc[:-1]
    # El backtest empieza cuando hay datos del benchmark (ACWX cotiza desde 2008).
    return monthly.loc[monthly.iloc[:, 0].first_valid_index():]


def load_rf(index):
    """Tasa libre de riesgo mensual (bono del Tesoro de EE. UU. a 3 meses) alineada al índice.

    Devuelve (serie, True) o, si no hay datos descargados, (ceros, False).
    """
    if not os.path.exists(RF_PATH) or not os.path.getsize(RF_PATH):
        return pd.Series(0.0, index=index), False
    y = pd.read_csv(RF_PATH, parse_dates=["timestamp"], index_col="timestamp")["value"]
    y = pd.to_numeric(y, errors="coerce").sort_index()  # rendimiento anual en %
    monthly = (1 + y / 100) ** (1 / 12) - 1
    monthly.index = monthly.index.to_period("M")
    aligned = monthly.reindex(index.to_period("M")).ffill().fillna(0.0)
    return pd.Series(aligned.values, index=index), True


def min_variance_weights(hist, max_weight=MAX_WEIGHT):
    """Pesos de mínima varianza (sin cortos, con tope por posición).

    Solo usa la covarianza, no los rendimientos esperados: estimar medias es lo que
    vuelve inestable a la frontera eficiente. La covarianza se encoge a la mitad
    hacia su diagonal para que pocos datos no den pesos extremos.
    """
    cov = hist.cov().values
    cov = 0.5 * cov + 0.5 * np.diag(np.diag(cov))
    n = len(cov)
    cap = max(max_weight, 1 / n)
    res = minimize(lambda w: w @ cov @ w, np.full(n, 1 / n), method="SLSQP", bounds=[(0, cap)] * n,
                   constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1}])
    w = np.clip(res.x, 0, None) if res.success else np.full(n, 1 / n)
    return pd.Series(w / w.sum(), index=hist.columns)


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

    # Solo son elegibles las que cotizaron este mes: una acción que dejó de cotizar
    # conservaría su última mediana para siempre y podría seguir entrando a la lista.
    available = stocks.notna()
    rank_up = up_capt.where(available).rank(axis=1, ascending=False, method="first")
    rank_down = down_capt.where(available).rank(axis=1, ascending=True, method="first")
    rank_now = rank_up.where(up, rank_down, axis=0)

    # Ranking calculado al cierre de t-1 → cartera que se mantiene durante t.
    selected = rank_now.shift(1) <= top_n

    port = stocks.where(selected).mean(axis=1).iloc[est_window:]

    # Variante: las mismas top_n, pero con pesos de mínima varianza (estimados solo con datos hasta t-1).
    port_mv = pd.Series(index=port.index, dtype=float)
    for t in port.index:
        picks = list(selected.columns[selected.loc[t]])
        past = stocks.loc[:t].iloc[:-1].tail(COV_WINDOW)[picks]
        picks = [c for c in picks if past[c].count() >= 24 and pd.notna(stocks.at[t, c])]
        if len(picks) < 2:
            port_mv[t] = stocks.loc[t, picks].mean() if picks else np.nan
            continue
        w = min_variance_weights(past[picks].dropna())
        port_mv[t] = float((w * stocks.loc[t, picks]).sum())

    return {
        "port_mv": port_mv,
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


def sharpe(r, rf):
    """Sharpe anualizado: exceso de rendimiento sobre la tasa libre de riesgo entre su volatilidad."""
    ex = r - rf.loc[r.index]
    return ex.mean() / ex.std() * np.sqrt(12)


def sortino(r, rf):
    """Sortino anualizado: como Sharpe, pero solo castiga la volatilidad por debajo de la tasa libre de riesgo.

    La desviación a la baja usa TODOS los meses (los que quedan por encima cuentan como 0).
    """
    ex = r - rf.loc[r.index]
    downside = np.sqrt((np.minimum(ex, 0) ** 2).mean())
    return ex.mean() / downside * np.sqrt(12)


def stats(r, rf=None):
    r = r.dropna()
    rf = pd.Series(0.0, index=r.index) if rf is None else rf
    growth = (1 + r).cumprod()
    years = len(r) / 12
    return pd.Series({
        "rend. acumulado": growth.iloc[-1] - 1,
        "rend. anualizado": growth.iloc[-1] ** (1 / years) - 1,
        "volatilidad anual": r.std() * np.sqrt(12),
        "máx. drawdown": (growth / growth.cummax() - 1).min(),
        "Sharpe": sharpe(r, rf),
        "Sortino": sortino(r, rf),
    })


def main():
    res = backtest(load_prices(av="--av" in sys.argv))
    port, bench, universe = res["port"], res["bench"], res["universe"]
    rf, has_rf = load_rf(res["stocks"].index)
    summary = pd.DataFrame({
        "modelo top {}".format(TOP_N): stats(port, rf),
        "top {} mín. varianza".format(TOP_N): stats(res["port_mv"], rf),
        "benchmark": stats(bench, rf),
        "universo (peso igual)": stats(universe, rf),
    })
    print("Backtest {} a {} ({} meses)".format(port.index[0].date(), port.index[-1].date(), len(port)))
    print("Sharpe y Sortino {}".format("con bonos del Tesoro a 3 meses como tasa libre de riesgo" if has_rf else "con tasa libre de riesgo 0 (falta cache/TREASURY_3M.csv)"))
    print(summary.round(3).to_string())
    print("meses en que el modelo le gana al benchmark: {:.0%} / al universo: {:.0%}".format((port > bench).mean(), (port > universe).mean()))
    print("\nTop {} para el siguiente mes (ranking al {}):".format(TOP_N, res["rank_now"].index[-1].date()))
    print(", ".join(top_picks(res["rank_now"])))


if __name__ == "__main__":
    main()
