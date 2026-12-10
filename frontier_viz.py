# -*- coding: utf-8 -*-
"""
Interactive visualization of the efficient frontier of the current list.

    python frontier_viz.py [output.html]   # frontier.html by default

Builds a self-contained page (no server needed) with three estimation windows
(3, 5 and 10 years): a cloud of possible portfolios, the list frontier, the
universe frontier, the capital market line, and a risk selector that shows the
weights of every portfolio on the frontier.
"""

import json
import os
import sys

from fetch_data import SYMBOLS
import frontier
from capture_model import TOP_N, backtest, load_prices
from publish import NAMES

WINDOWS = [36, 60, 120]
TEMPLATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontier_template.html")


def main():
    build(sys.argv[1] if len(sys.argv) > 1 else "frontier.html")


def build(out):
    res = backtest(load_prices(av=True))
    data = {"top_n": TOP_N, "names": {s: NAMES.get(s, s) for s in SYMBOLS.values()}, "windows": {}}
    for w in WINDOWS:
        d = frontier.compute(res, window=w)
        d.pop("columns", None)
        data["windows"][str(w)] = d
    html = open(TEMPLATE, encoding="utf-8").read().replace("/*__DATA__*/null", json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    open(out, "w", encoding="utf-8").write(html)
    print("page:", out)


if __name__ == "__main__":
    main()
