# -*- coding: utf-8 -*-
"""
Monthly publication: this month's top 10 and the real track record of the previous lists.

    python publish.py            # writes track/YYYY-MM.md, .json, .pdf, .png, -frontier.png and -frontier.svg, and appends to track/picks.csv
    python publish.py --dry-run  # only prints the text and saves the images as muestra*.png

- Uses Tiingo prices (prices.csv), cross-checked against Alpha Vantage; they must reach last month's close,
  otherwise nothing is published.
- track/picks.csv is the record: each list is appended once and never rewritten.
  The track record is computed from those published lists, not from the backtest.
- Returns run month-end to month-end, equal-weighted.
- The .md is for a newsletter; the .png (1080x1350) for social networks such as LinkedIn.
"""

import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
import textwrap
from datetime import date

import pandas as pd

import brand
import frontier
from brand import DISCLAIMER, month
from fetch_data import SYMBOLS
import capture_model
import crosscheck
import report
import shadow
import track
from capture_model import backtest, load_prices, load_rf, sharpe, sortino, top_picks

MIN_MONTHS_RATIOS = 12  # Sharpe and Sortino mean little with fewer months
PUBLISH_BY_DAY = 5  # a list is only published in the first days of its month
ALERT_FROM_DAY = 3  # from this day on, a month without its list fails the workflow (tools/check_published.py)

# Rehearsal (update workflow, input "rehearsal"): pretend another date and first list to run the
# whole publication end to end without pushing anything. Ignored unless RANKMEAN_REHEARSAL=1.
REHEARSAL = os.environ.get("RANKMEAN_REHEARSAL") == "1"
FIRST_LIST = pd.Period(os.environ.get("RANKMEAN_FIRST_LIST", "2027-01") if REHEARSAL else "2027-01", "M")  # the public record starts here


def today():
    if REHEARSAL and os.environ.get("RANKMEAN_TODAY"):
        return date.fromisoformat(os.environ["RANKMEAN_TODAY"])
    return date.today()


def publication_window(holding, today):
    """Why a list for `holding` cannot be published on `today`, or None if it can.

    Returns are measured from the previous month-end close, so a list published late in
    its month would count days already known at publication: that would be look-ahead."""
    if holding < FIRST_LIST:
        return "The public record starts with the {} list.".format(FIRST_LIST)
    if pd.Period(today, "M") != holding:
        return "Prices end before the {} list is due.".format(holding)
    if today.day > PUBLISH_BY_DAY:
        return ("Too late to publish the {} list: lists are published by day {} of their month, "
                "because returns run from the previous month-end close.".format(holding, PUBLISH_BY_DAY))
    return None

TRACK = "track"
PICKS = os.path.join(TRACK, "picks.csv")
PICK_COLUMNS = ["as_of", "rank", "column", "symbol", "published_at"]


def now_utc():
    """Publication time; a rehearsal pretends 02:30 UTC of its date, like the scheduled run."""
    if REHEARSAL and os.environ.get("RANKMEAN_TODAY"):
        return dt.datetime.fromisoformat(os.environ["RANKMEAN_TODAY"] + "T02:30:00+00:00")
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
METHOD = ("Each month the universe is ranked by up capture if the prior month rose, or by down capture if it fell "
          "(expanding medians, using past data only). Returns run month-end to month-end, equal-weighted, "
          "dividends included, before transaction costs.")
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV"]

# Current trading name of each Alpha Vantage symbol.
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


def num(x):
    """Two decimals with a typographic minus sign (in the number only)."""
    return "{:.2f}".format(x).replace("-", "−")


def pct(x):
    if pd.isna(x):
        return "—"
    return "{:+.1f}%".format(x * 100).replace("-", "−")


def cross_check_gate(res, picks, as_of):
    """Reasons not to publish: incomplete or mismatched vendor coverage, or an unconfirmed latest month."""
    primary = pd.read_csv(capture_model.PRICES, index_col=0, parse_dates=True)
    comparison = crosscheck.compare(primary)
    problems = []
    for row in comparison.itertuples():
        if row.status == "missing":
            problems.append("{}: no secondary-vendor history".format(row.symbol))
        elif row.status == "insufficient":
            problems.append("{}: only {} overlapping months; {} required".format(
                row.symbol, row.months, crosscheck.MIN_MONTHS))
        elif row.status == "mismatch":
            problems.append("{}: history does not match the second vendor".format(row.symbol))
    return problems + crosscheck.verify_list(primary, [res["bmk"].name] + picks, as_of)


def publication_picks(rank_now):
    picks = top_picks(rank_now)
    if len(picks) != capture_model.TOP_N:
        sys.exit("No list: only {} of {} names meet the regime-history requirement.".format(
            len(picks), capture_model.TOP_N))
    return picks


def build():
    """Computes this month's list and the real track record."""
    res = backtest(load_prices(av=True))
    as_of = res["rank_now"].index[-1]
    regime = capture_model.market_regime(res["bmk"].loc[as_of])
    if regime is None:
        sys.exit("No list: ACWX has no positive or negative return for {}.".format(as_of.to_period("M")))
    holding = as_of.to_period("M") + 1  # the month the list is held
    blocked = publication_window(holding, today())
    if blocked and "--dry-run" not in sys.argv:
        sys.exit(blocked)
    picks = publication_picks(res["rank_now"])
    check = cross_check_gate(res, picks, as_of)
    if check and "--dry-run" not in sys.argv:
        sys.exit("Not published: vendor coverage or latest-month validation failed.\n- " + "\n- ".join(check))

    log = pd.read_csv(PICKS, parse_dates=["as_of"]) if os.path.exists(PICKS) else pd.DataFrame(columns=PICK_COLUMNS)
    if (log["as_of"] == as_of).any():
        published = list(log.loc[log["as_of"] == as_of].sort_values("rank")["column"])
        if published != picks:
            sys.exit("The {} list was already published and differs from the current one; the record is never rewritten.".format(holding))
    else:
        published_at = now_utc().isoformat(timespec="seconds")  # the follower's clock starts here (track.py)
        new = pd.DataFrame({"as_of": as_of, "rank": range(1, len(picks) + 1), "column": picks,
                            "symbol": [SYMBOLS[c] for c in picks], "published_at": published_at})
        log = pd.concat([log, new], ignore_index=True)

    # Real track record: each list from the first close after its publication to the first close
    # after the next one (track.py); the previous list's last day is still provisional here.
    stocks = res["stocks"]
    daily = track.load_daily()
    if daily is None and "--dry-run" not in sys.argv:
        sys.exit("{} is missing: run fetch_data.py (Tiingo daily prices).".format(track.DAILY_OUT))
    months = pd.date_range(stocks.index[0], stocks.index[-1] + pd.offsets.MonthEnd(2), freq="BME")
    rf, _ = load_rf(months)
    hist = track.record(log, daily, rf)
    return {
        "as_of": as_of, "holding": holding, "log": log, "n_universe": stocks.shape[1],
        "picks": [(SYMBOLS[c], NAMES.get(SYMBOLS[c], SYMBOLS[c])) for c in picks],
        "hist": hist,
        "frontier": frontier.compute(res),
        "res": res,
        "columns": picks,
    }


REPO_URL = "https://github.com/LuisFalva/rankmean"


def git(*args):
    try:
        return subprocess.check_output(["git", *args], text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def manifest(d):
    """Everything needed to reproduce and audit this list: code version, data fingerprint,
    parameters, the market regime that chose the ranking, and each pick's capture values."""
    res, as_of = d["res"], d["as_of"]
    bmk_ret = float(res["bmk"].loc[as_of])
    regime = capture_model.market_regime(bmk_ret)
    commit = git("rev-parse", "HEAD")
    prices = open(capture_model.PRICES, "rb").read()
    eligible = res["rank_now"].loc[as_of].dropna().index
    return {
        "list": str(d["holding"]),
        "as_of": str(as_of.date()),
        "generated_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
        "code": {"commit": commit, "uncommitted_changes": bool(git("status", "--porcelain", "--", "*.py")),
                 "url": "{}/tree/{}".format(REPO_URL, commit) if commit else None},
        "published_at": str(d["log"].loc[d["log"]["as_of"] == as_of, "published_at"].iloc[0]),
        "measurement": "track record from the first U.S. close after publication to the first close after the next list (track.py)",
        "data": {"source": "Tiingo end-of-day prices, dividend- and split-adjusted, month-end",
                 "daily_prices_sha256": hashlib.sha256(open(track.DAILY_OUT, "rb").read()).hexdigest() if os.path.exists(track.DAILY_OUT) else None,
                 "prices_sha256": hashlib.sha256(prices).hexdigest(),
                 "first_month": str(res["stocks"].index[0].date()), "last_month": str(res["stocks"].index[-1].date()),
                 "risk_free_rate": "FRED TB3MS (3-month U.S. Treasury bill)" if load_rf(res["stocks"].index)[1] else "not available (0 used)",
                 "cross_check": {**crosscheck.summary(crosscheck.compare(pd.read_csv(capture_model.PRICES, index_col=0, parse_dates=True))),
                                 "latest_month_confirmed": "benchmark and every list member, within {:.0f} pp".format(crosscheck.MAX_LAST_GAP * 100)}},
        "parameters": {"top_n": capture_model.TOP_N, "estimation_window_months": capture_model.EST_WINDOW,
                       "minimum_regime_observations": capture_model.MIN_REGIME_OBSERVATIONS,
                       "cost_bps_per_side": capture_model.COST_BPS, "frontier_window_months": frontier.FRONTIER_WINDOW},
        "signal": {"benchmark": "ACWX", "benchmark_return_in_as_of_month": round(bmk_ret, 6), "regime": regime,
                   "ranked_by": "up capture (higher is better)" if regime == "up" else "down capture (lower is better)"},
        "universe": {"eligible": len(eligible), "symbols": sorted(SYMBOLS[c] for c in eligible)},
        "picks": [{"rank": i, "symbol": SYMBOLS[c], "name": NAMES.get(SYMBOLS[c], SYMBOLS[c]),
                   "up_capture": round(float(res["up_capture"].at[as_of, c]), 6),
                   "down_capture": round(float(res["down_capture"].at[as_of, c]), 6),
                   "up_observations": int(res["up_observations"].at[as_of, c]),
                   "down_observations": int(res["down_observations"].at[as_of, c])}
                  for i, c in enumerate(d["columns"], 1)],
    }


RECORD_KEYS = ["model", "universe", "acwi", "benchmark"]  # the universe first: the fair comparison
RECORD_LABELS = {"model": "Published list", "universe": "Universe, equal-weighted", "acwi": "ACWI", "benchmark": "ACWX"}


def ratios_of(hist, fn):
    """Sharpe or Sortino of each column against the 3-month Treasury rate; empty with a short record."""
    if len(hist) < MIN_MONTHS_RATIOS:
        return []
    rf = pd.Series(hist["rf"].values)
    return ["—" if hist[k].isna().any() or rf.isna().any()
            else "{:.2f}".format(fn(pd.Series(hist[k].values), rf)).replace("-", "−") for k in RECORD_KEYS]


def as_of_text(ts):
    return "{} {}, {}".format(brand.MONTHS[ts.month - 1], ts.day, ts.year)


def render_md(d):
    hist = d["hist"]
    lines = ["# The {} list".format(month(d["holding"])), "",
             "The {} stocks and ETFs that have behaved best against the global market (ACWX) in rising and falling months, "
             "as of the close of {}.".format(len(d["picks"]), as_of_text(d["as_of"])), "",
             "| # | Ticker | Name |", "|---:|---|---|"]
    lines += ["| {} | {} | {} |".format(i, s, n) for i, (s, n) in enumerate(d["picks"], 1)]
    lines.append("")
    lines += ["Results are measured as a follower could have earned them: from the first U.S. close after this list is "
              "published to the first close after the next one, against the {} names of the universe at equal weights, "
              "ACWI and ACWX over the same days. The track record on the site updates every day.".format(d["n_universe"]), ""]
    f = d["frontier"]
    sh = {k: frontier.sharpe_of(f[k], f["rf"]) for k in ["equal", "max_sharpe", "market"]}
    lines += ["## The efficient frontier", "",
              "![Efficient frontier of the list]({}-frontier.png)".format(d["holding"]), "",
              "Over the last {} months, the equal-weighted list carries an expected Sharpe ratio of **{}**, against **{}** "
              "for the best possible blend of the same names (maximum Sharpe) and **{}** for the global market. "
              "Expected returns are drawn from the past: the frontier compares risk and reward, it does not set weights."
              .format(f["months"], *(num(sh[k]) for k in ["equal", "max_sharpe", "market"])), ""]
    lines += ["**Method.** " + METHOD, "", "*{}*".format(DISCLAIMER), ""]
    return "\n".join(lines)


def render_png(d, path):
    """Portrait 1080x1350 image for social networks: list, last month's result and cumulative curve."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    brand.setup(plt)
    BG, INK, INK2 = brand.BG, brand.INK, brand.INK2
    COLORS = {"model": brand.NAVY, "benchmark": brand.OXBLOOD, "universe": brand.BRASS}
    LABELS = {"model": "Published list", "benchmark": "Global market (ACWX)", "universe": "Universe, equal-weighted"}

    fig = plt.figure(figsize=(7.2, 9), dpi=150, facecolor=BG)
    hist = d["hist"]

    def text(x, y, s, size, color=INK, weight="normal", **kw):
        fig.text(x, y, s, fontsize=size, color=color, weight=weight, **kw)

    text(0.07, 0.945, "RANKMEAN", 9, INK2, "bold")
    text(0.07, 0.905, "The {} list".format(month(d["holding"])), 22, weight="bold")
    text(0.07, 0.872, "The {} stocks and ETFs that have behaved best against the global market".format(len(d["picks"])), 10, INK2)
    text(0.07, 0.852, "in rising and falling months · as of {}".format(as_of_text(d["as_of"])), 10, INK2)

    top = 0.80
    for i, (sym, name) in enumerate(d["picks"]):
        col, row = divmod(i, 5)
        x, y = 0.07 + col * 0.45, top - row * 0.045
        text(x + 0.025, y, str(i + 1), 10, INK2, ha="right")
        text(x + 0.04, y, sym, 11, weight="bold")
        text(x + 0.04, y - 0.018, name if len(name) <= 34 else name[:33] + "…", 8.5, INK2)

    fig.add_artist(plt.Line2D([0.07, 0.93], [0.555, 0.555], color=brand.RULE, lw=1))

    if hist.empty:
        text(0.07, 0.50, "The first published list.", 14, weight="bold")
        text(0.07, 0.47, "The month-by-month track record begins with the next list.", 10, INK2)
        text(0.07, 0.39, "How the list is built", 11, weight="bold")
        for i, line in enumerate(textwrap.wrap(METHOD, 78)):
            text(0.07, 0.355 - i * 0.026, line, 10, INK2)
    elif hist[["model", "benchmark", "universe"]].isna().any().any():
        text(0.07, 0.50, "Track record incomplete", 14, weight="bold")
        text(0.07, 0.47, "Missing adjusted prices; no return is estimated or reweighted.", 10, INK2)
        text(0.07, 0.39, "How the list is built", 11, weight="bold")
        for i, line in enumerate(textwrap.wrap(METHOD, 78)):
            text(0.07, 0.355 - i * 0.026, line, 10, INK2)
    else:
        last = hist.iloc[-1]
        text(0.07, 0.515, "{} in review".format(month(last["period"])), 11, weight="bold")
        for j, k in enumerate(["model", "benchmark", "universe"]):
            x = 0.07 + j * 0.30
            text(x, 0.462, pct(last[k]), 20, weight="bold")
            fig.add_artist(plt.Line2D([x, x + 0.03], [0.447, 0.447], color=COLORS[k], lw=3, solid_capstyle="round"))
            text(x + 0.04, 0.441, LABELS[k], 8.5, INK2)

        ax = fig.add_axes([0.07, 0.12, 0.66, 0.26], facecolor=BG)
        first = hist["period"].iloc[0] - 1
        xs = [first] + list(hist["period"])
        SHORT = {"model": "List", "benchmark": "ACWX", "universe": "Universe"}
        ends = {}
        for k in ["universe", "benchmark", "model"]:  # the list drawn on top
            ys = [0.0] + list(((1 + hist[k]).cumprod() - 1) * 100)
            ax.plot(range(len(xs)), ys, color=COLORS[k], lw=2, solid_capstyle="round", zorder=3 if k == "model" else 2)
            ax.plot(len(xs) - 1, ys[-1], "o", ms=5, color=COLORS[k], mec=BG, mew=1.5, zorder=4)
            ends[k] = ys[-1]
        # Labels at the end of each line, spaced so they do not overlap.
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
        ax.set_xticklabels(["{} ’{:02d}".format(brand.MONTHS_SHORT[p.month - 1], p.year % 100) for p in xs], fontsize=8, color=INK2)
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: "{:+.0f}%".format(v).replace("-", "−") if v else "0%"))
        ax.tick_params(axis="y", labelsize=8, colors=INK2, length=0)
        ax.tick_params(axis="x", length=0)
        ax.grid(axis="y", color=brand.RULE, lw=0.8)
        for sp in ax.spines.values():
            sp.set_visible(False)
        text(0.07, 0.40, "Cumulative since the first list", 11, weight="bold")

    text(0.07, 0.045, DISCLAIMER, 7, INK2)
    text(0.07, 0.025, "Returns include dividends, before transaction costs.", 7, INK2)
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
        print("already exists", out)
        return
    d["log"].assign(as_of=pd.to_datetime(d["log"]["as_of"]).dt.date).to_csv(PICKS, index=False)
    render_png(d, os.path.join(TRACK, "{}.png".format(d["holding"])))
    man = manifest(d)
    json.dump(man, open(os.path.join(TRACK, "{}.json".format(d["holding"])), "w"), indent=1)
    frontier.render_png(d["frontier"], os.path.join(TRACK, "{}-frontier.png".format(d["holding"])))
    frontier.render_svg(d["frontier"], os.path.join(TRACK, "{}-frontier.svg".format(d["holding"])))
    try:  # the two-page PDF report; a failure here never blocks the publication
        report.render_pdf(json.loads(json.dumps(man, default=str)), d["hist"], d["frontier"], len(SYMBOLS) - 1,
                          os.path.join(TRACK, "{}.pdf".format(d["holding"])))
    except Exception as e:  # noqa: BLE001
        print("report: PDF not written ({})".format(e))
    shadow.record(d["res"], d["as_of"])  # recorded, not published as a list (documentation/EXPERIMENTS.md)
    open(out, "w").write(text)
    print("published", out)


if __name__ == "__main__":
    main()
