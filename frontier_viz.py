# -*- coding: utf-8 -*-
"""
Visualización interactiva de la frontera eficiente de la lista vigente.

    python frontier_viz.py [salida.html]   # por defecto frontera.html

Genera una página autocontenida (sin servidor) con tres ventanas de estimación
(3, 5 y 10 años): nube de carteras posibles, frontera de la lista, frontera del
universo, línea del mercado de capitales y un selector de riesgo que muestra los
pesos de cada cartera de la frontera.
"""

import json
import os
import sys

from fetch_data import SYMBOLS
import frontier
from model1 import TOP_N, backtest, load_prices
from publish import NAMES

WINDOWS = [36, 60, 120]
TEMPLATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontier_template.html")


def main():
    build(sys.argv[1] if len(sys.argv) > 1 else "frontera.html")


def build(out):
    res = backtest(load_prices(av=True))
    data = {"top_n": TOP_N, "names": {s: NAMES.get(s, s) for s in SYMBOLS.values()}, "windows": {}}
    for w in WINDOWS:
        d = frontier.compute(res, window=w)
        d.pop("columns", None)
        data["windows"][str(w)] = d
    html = open(TEMPLATE, encoding="utf-8").read().replace("/*__DATA__*/null", json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    open(out, "w", encoding="utf-8").write(html)
    print("página:", out)


if __name__ == "__main__":
    main()
