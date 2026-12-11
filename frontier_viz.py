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


def static_table(d, names):
    """The per-stock table of one window, in the same format the page's script draws."""
    import html as h
    sh = lambda r, v: (r - d["rf"]) / v
    mi = max(range(len(d["curve"])), key=lambda i: sh(d["curve"][i]["ret"], d["curve"][i]["vol"]))
    pct = lambda x: "{:+.1f}%".format(x * 100).replace("-", "−")
    w = lambda x: "—" if x < 0.0005 else "{:.1f}%".format(x * 100)
    rows = "".join(
        '<tr><td class="tick">{}</td><td class="name">{}</td><td class="r">{}</td><td class="r">{:.1f}%</td>'
        '<td class="r">{:.2f}</td><td class="r">{:.2f}</td><td class="r">{}</td><td class="r">{}</td></tr>'.format(
            h.escape(s), h.escape(names.get(s, s)), pct(d["mu"][i]), d["vol"][i] * 100, sh(d["mu"][i], d["vol"][i]),
            d["sortino"][i], w(d["curve"][0]["w"][i]), w(d["curve"][mi]["w"][i])) for i, s in enumerate(d["symbols"]))
    return ('<thead><tr><th>Stock</th><th>Name</th><th class="r">Exp. return</th><th class="r">Volatility</th><th class="r">Sharpe</th>'
            '<th class="r">Sortino</th><th class="r">Min. variance weight</th><th class="r">Max. Sharpe weight</th></tr></thead>'
            '<tbody>{}</tbody>'.format(rows))


def build(out):
    res = backtest(load_prices(av=True))
    data = {"top_n": TOP_N, "names": {s: NAMES.get(s, s) for s in SYMBOLS.values()}, "windows": {}}
    for w in WINDOWS:
        d = frontier.compute(res, window=w)
        d.pop("columns", None)
        data["windows"][str(w)] = d
    html = open(TEMPLATE, encoding="utf-8").read().replace("/*__DATA__*/null", json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    # The default window's table is written into the page too, so the numbers can be read and
    # audited without JavaScript; the script redraws it when another window is chosen.
    default = "60" if "60" in data["windows"] else next(iter(data["windows"]))
    html = html.replace('<table class="data" id="table"></table>', '<table class="data" id="table">{}</table>'.format(
        static_table(data["windows"][default], data["names"])), 1)
    open(out, "w", encoding="utf-8").write(html)
    with open(os.path.join(os.path.dirname(out) or ".", "frontier-data.json"), "w", encoding="utf-8") as f:
        json.dump({"note": "Estimated from past monthly returns (in hindsight); long only. See frontier.py.", **data},
                  f, ensure_ascii=False, indent=1)
    print("page:", out)


if __name__ == "__main__":
    main()
