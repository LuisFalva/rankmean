# -*- coding: utf-8 -*-
"""
Monthly report in PDF: a formal two-page document for each published list.

    Page 1  the list with its capture ratios, and the efficient frontier (Figure 1)
    Page 2  track record, method, data and reproducibility, sources, references, disclaimer

publish.py calls render_pdf() in the same run that publishes the list; the PDF is written
next to the other files of the month (track/YYYY-MM.pdf) and linked from the site. The page
is HTML printed to PDF by headless Chrome (CHROME, or the usual install paths); without
Chrome the report is skipped with a warning and the publication goes ahead.
"""

import html as html_lib
import os
import re
import shutil
import subprocess
import tempfile

import brand
import frontier
import pandas as pd

MAX_PAGES = 2
TRACK_ROWS = 6  # months of track record shown (plus the cumulative row); the full record is on the site
REPO_URL = "https://github.com/LuisFalva/rankmean"
SITE_URL = "https://luisfalva.github.io/rankmean"

SOURCES = [
    ("Prices", "Tiingo end-of-day prices, adjusted for dividends and splits, month-end closes."),
    ("Cross-check", "Alpha Vantage TIME_SERIES_MONTHLY_ADJUSTED, an independent vendor, compared series by series."),
    ("Risk-free rate", "Federal Reserve Bank of St. Louis, FRED series TB3MS (3-month U.S. Treasury bill, secondary market)."),
    ("Benchmark", "iShares MSCI ACWI ex U.S. ETF (ACWX), total return from adjusted prices."),
]
REFERENCES = [
    "Markowitz, H. (1952). Portfolio selection. <i>Journal of Finance</i>, 7(1), 77–91.",
    "Sharpe, W. F. (1966). Mutual fund performance. <i>Journal of Business</i>, 39(1), 119–138.",
    "Sortino, F. A., &amp; Price, L. N. (1994). Performance measurement in a downside risk framework. <i>Journal of Investing</i>, 3(3), 59–64.",
    "Bacon, C. R. (2008). <i>Practical Portfolio Performance Measurement and Attribution</i> (2nd ed.). Wiley.",
    "Brown, S. J., Goetzmann, W., Ibbotson, R. G., &amp; Ross, S. A. (1992). Survivorship bias in performance studies. <i>Review of Financial Studies</i>, 5(4), 553–580.",
    "Bailey, D. H., &amp; López de Prado, M. (2014). The deflated Sharpe ratio. <i>Journal of Portfolio Management</i>, 40(5), 94–107.",
]

CSS = """
@page { size: Letter; margin: 0.55in 0.7in 0.65in; }
@page { @bottom-left { content: "rankmean · Monthly list report"; font: 8pt "Inter", Arial, sans-serif; color: #5b6372; }
        @bottom-right { content: "Page " counter(page) " of " counter(pages); font: 8pt "Inter", Arial, sans-serif; color: #5b6372; } }
:root { --bg: #ffffff; --surface: #ffffff; --fg: #151a22; --muted: #5b6372; --faint: #9aa2b1; --line: #d9dee7; --grid: #edf0f5;
  --list: #257de0; --market: #f47230; --minvar: #00b894; --neg: #b4433b;
  --serif: "STIX Two Text", "Iowan Old Style", Georgia, "Liberation Serif", serif;
  --sans: "Inter", "Helvetica Neue", Arial, "Liberation Sans", sans-serif;
  --mono: "IBM Plex Mono", Menlo, "Liberation Mono", monospace; }
* { box-sizing: border-box; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { margin: 0; color: var(--fg); font: 10pt/1.42 var(--serif); }
.mast { display: flex; justify-content: space-between; align-items: baseline; font: 600 7.5pt var(--sans);
  letter-spacing: .12em; text-transform: uppercase; color: var(--muted); border-bottom: 1.5pt solid var(--fg); padding-bottom: 5pt; }
h1 { font: 600 20pt/1.15 var(--serif); margin: 9pt 0 2pt; letter-spacing: -.01em; }
.sub { color: var(--muted); font-size: 9pt; margin: 0 0 7pt; }
.facts { display: grid; grid-template-columns: repeat(4, 1fr); border-top: .6pt solid var(--line); border-bottom: .6pt solid var(--line); margin-bottom: 4pt; }
.facts div { padding: 4.5pt 8pt 4.5pt 0; white-space: nowrap; }
.facts div > span { display: block; font: 600 6.8pt var(--sans); letter-spacing: .1em; text-transform: uppercase; color: var(--muted); }
.facts b { font: 600 9.5pt var(--sans); }
h2 { font: 600 11.5pt var(--serif); margin: 10pt 0 4pt; }
h2 .n { color: var(--muted); font-weight: 400; margin-right: 4pt; }
p { margin: 0 0 6pt; text-align: justify; hyphens: auto; }
table { border-collapse: collapse; width: 100%; font: 8.6pt/1.3 var(--sans); }
th, td { padding: 2.7pt 6pt; border-bottom: .5pt solid var(--line); text-align: left; white-space: nowrap; }
thead th { font: 600 6.8pt var(--sans); letter-spacing: .09em; text-transform: uppercase; color: var(--muted); border-bottom: .9pt solid var(--fg); }
.r { text-align: right; font-family: var(--mono); font-variant-numeric: tabular-nums; }
thead th.r { font-family: var(--sans); }
.tick { font-family: var(--mono); font-weight: 500; }
.name { color: var(--muted); }
.neg { color: var(--neg); }
tr.total td { border-top: .9pt solid var(--fg); font-weight: 600; }
.note { font-size: 8.2pt; color: var(--muted); margin-top: 4pt; }
figure { width: 5.2in; margin: 2pt auto 0; }
figure svg { display: block; width: 100%; height: auto; }
figure svg text { font-family: var(--sans) !important; }
figcaption { font-size: 8.2pt; line-height: 1.35; color: var(--muted); margin: 2pt 0 5pt; text-align: justify; }
figcaption b { color: var(--fg); }
.below { width: 5.2in; margin: 0 auto; }
.page2 { break-before: page; }
.page2 p { font-size: 9.4pt; line-height: 1.38; }
.page2 h2 { margin: 9pt 0 3pt; }
.page2 h2:first-child { margin-top: 0; }
.kv td:first-child { color: var(--muted); width: 1.45in; font-family: var(--sans); }
.kv td { white-space: normal; vertical-align: top; }
.hash { font: 7.6pt var(--mono); word-break: break-all; }
.cols { display: grid; grid-template-columns: 1fr 1.35fr; gap: 0 18pt; }
ol.refs, ul.src { margin: 0; padding-left: 13pt; font-size: 8.2pt; line-height: 1.32; }
ol.refs li, ul.src li { margin-bottom: 2.5pt; }
.disclaimer { margin-top: 10pt; border-top: .6pt solid var(--line); padding-top: 6pt; font-size: 7.8pt; color: var(--muted); text-align: justify; }
a { color: inherit; text-decoration: none; }
"""


def esc(x):
    return html_lib.escape(str(x))


def pct(x, digits=2):
    if pd.isna(x):
        return "—"
    s = "{:+.{}f}%".format(x * 100, digits).replace("-", "−")
    return '<span class="neg">{}</span>'.format(s) if x < 0 else s


def month_text(period):
    return "{} {}".format(brand.MONTHS[period.month - 1], period.year)


def date_text(iso):
    y, m, d = (int(x) for x in iso[:10].split("-"))
    return "{} {}, {}".format(brand.MONTHS[m - 1], d, y)


def svg_inline(f):
    """The site's theme-aware chart, in a wider shape so page 1 holds the list and the figure."""
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "f.svg")
        frontier.render_svg(f, path, size=(7.2, 4.0))
        svg = open(path, encoding="utf-8").read()
    return re.sub(r'aria-label="[^"]*"', 'aria-label="Figure 1. Efficient frontier of the list"', svg, count=1)


def build_html(man, hist, f, n_universe):
    """The report page. man: the publication manifest; hist: the track record (period, model,
    benchmark, universe); f: frontier data."""
    sig, data, code = man["signal"], man["data"], man["code"]
    xc = data["cross_check"]
    regime = sig["regime"]
    holding = man["list"]
    y, m = (int(x) for x in holding.split("-"))
    title = "The {} {} list".format(brand.MONTHS[m - 1], y)
    sh = {k: frontier.sharpe_of(f[k], f["rf"]) for k in ["equal", "min_var", "max_sharpe", "market"]}

    rows = "".join(
        '<tr><td class="r">{}</td><td class="tick">{}</td><td class="name">{}</td><td class="r">{:.3f}</td><td class="r">{:.3f}</td></tr>'
        .format(p["rank"], esc(p["symbol"]), esc(p["name"]), p["up_capture"], p["down_capture"]) for p in man["picks"])

    keys = ["model", "universe", "acwi", "benchmark"]
    if hist is None or len(hist) == 0:
        track = ("<p>This is the first published list. Its result will be measured as a follower could have earned it: "
                 "from the first U.S. close after publication to the first close after the next list, against the universe "
                 "at equal weights, ACWI and ACWX over the same days.</p>")
    else:
        shown = hist.tail(TRACK_ROWS)
        day = lambda t: "{} {}".format(t.strftime("%b"), t.day)
        body = "".join('<tr><td>{}{}</td><td class="name">{} – {}</td>{}</tr>'.format(
            month_text(r["period"]), ("" if r["final"] else " †") + (" ‡" if any(pd.isna(r[k]) for k in keys) else ""),
            day(r["entry"]), day(r["exit"]),
            "".join('<td class="r">{}</td>'.format(pct(r[k]) if r[k] == r[k] else "—") for k in keys)) for _, r in shown.iterrows())
        acc = (1 + hist[keys]).prod(min_count=len(hist)) - 1
        body += '<tr class="total"><td>Cumulative</td><td class="name">{} lists</td>{}</tr>'.format(
            len(hist), "".join('<td class="r">{}</td>'.format(pct(acc[k])) for k in keys))
        more = "" if len(hist) <= TRACK_ROWS else " Only the last {} lists are shown; the full record is on the site.".format(TRACK_ROWS)
        prov = "" if hist["final"].all() else " † Provisional: the window closes at the first close after this report."
        if hist[keys].isna().any().any():
            prov += " ‡ Incomplete: missing adjusted prices are not reweighted; affected returns and cumulative figures are withheld."
        track = ('<table><thead><tr><th>List</th><th>Held</th><th class="r">Published list</th><th class="r">Universe, equal-wt.</th>'
                 '<th class="r">ACWI</th><th class="r">ACWX</th></tr></thead><tbody>{}</tbody></table>'
                 '<p class="note">From the first U.S. close after each list was published to the first close after the next one; '
                 'dividends included, before transaction costs. The universe at equal weights is the fair comparison.{}{}</p>'.format(body, prov, more))

    missing = xc.get("series_without_secondary_data", 0)
    insufficient = xc.get("series_insufficient_history", 0)
    if missing or insufficient or xc["series_flagged"]:
        check = "Coverage incomplete: {} missing, {} with fewer than {} overlapping months, mismatches: {}.".format(
            missing, insufficient, xc.get("thresholds", {}).get("minimum_overlapping_months", 24),
            ", ".join(xc["series_flagged"]) or "none")
    elif xc["series_compared"] and xc["lowest_correlation"] is not None:
        check = ("{} series compared, none flagged; lowest correlation {:.3f}, largest typical monthly gap {:.2f} pp. "
                 "Latest month confirmed for the benchmark and every list member, within 1 pp.".format(
                     xc["series_compared"], xc["lowest_correlation"], xc["largest_typical_gap_pp"]))
    else:
        check = "No secondary-vendor history available."
    kv = [
        ("Generated", "{} UTC".format(man["generated_at"].replace("T", " ")[:19])),
        ("Code", '<span class="hash">{}</span> · {}'.format(esc(code["commit"] or "not recorded"), esc(REPO_URL))),
        ("Price data", "{} to {} · SHA-256 <span class=\"hash\">{}</span>".format(
            esc(data["first_month"]), esc(data["last_month"]), esc(data["prices_sha256"]))),
        ("Cross-check", esc(check)),
        ("Risk-free rate", "{} · {:.2%} a year over the frontier window".format(esc(data["risk_free_rate"]), f["rf"])),
        ("Parameters", "Top {top_n}, equal weights; {minimum_regime_observations}-observation minimum per regime; "
                       "{estimation_window_months}-month warm-up; frontier window {frontier_window_months} months".format(**man["parameters"])),
        ("Manifest", "{}/blob/master/track/{}.json".format(REPO_URL, esc(holding))),
    ]
    kv_rows = "".join("<tr><td>{}</td><td>{}</td></tr>".format(k, v) for k, v in kv)

    ranked = "down capture, lower is better" if regime == "down" else "up capture, higher is better"
    return """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>rankmean · {title}</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=STIX+Two+Text:ital,wght@0,400;0,600;1,400&family=Inter:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=block">
<style>{css}</style></head><body>
<div class="mast"><span>rankmean · Monthly list report</span><span>No. {holding}</span></div>
<h1>{title}</h1>
<p class="sub">Ranking as of the close of {asof} · published {gen} · {site}</p>
<div class="facts">
 <div><span>Market last month</span><b>ACWX {bret}</b></div>
 <div><span>Ranked by</span><b>{rankby}</b></div>
 <div><span>Eligible universe</span><b>{elig} of {nuni} securities</b></div>
 <div><span>Data verification</span><b>{nchk} of {nchk_all} series confirmed</b></div>
</div>

<h2><span class="n">1</span>The list</h2>
<p>The {n} stocks and ETFs ranked highest at the close of {asof}, ranked by {ranked}. Capture ratios are expanding medians of each security's return relative to the market, from past data only; each regime needs at least 12 observations (Section 4).</p>
<table><thead><tr><th class="r">#</th><th>Ticker</th><th>Name</th><th class="r">Up capture</th><th class="r">Down capture</th></tr></thead><tbody>{rows}</tbody></table>

<h2><span class="n">2</span>The efficient frontier</h2>
<figure>{svg}<figcaption><b>Figure 1.</b> Expected annual return against volatility, last {months} months of monthly returns to {fasof}; long only. Solid line: efficient frontier of the list [1]; dashed: the whole universe.</figcaption></figure>
<div class="below"><p>The equal-weighted list carries an expected Sharpe ratio [2] of <b>{s_eq:.2f}</b>, against <b>{s_mx:.2f}</b> for the best blend of the same names, <b>{s_mv:.2f}</b> for the minimum-variance blend and <b>{s_mk:.2f}</b> for the global market. Expected returns come from the past and are noisy: the frontier compares risk and reward; it does not set weights.</p></div>

<section class="page2">
<h2><span class="n">3</span>Track record</h2>
{track}

<h2><span class="n">4</span>Method</h2>
<p>Each security in a fixed universe of {nuni} U.S.-listed stocks, ADRs and ETFs has an <i>up capture</i> and a <i>down capture</i>: the medians of its return divided by the benchmark's over all past rising and falling months. After a rising month the universe is ranked by up capture; after a falling month, by down capture; the top ten are held at equal weights. A list is published once, by the fifth day of its month, only when a second vendor confirms the data, and is never revised. Results run from the first close after publication; Sharpe [2] and Sortino [3] ratios follow standard practice [4]. Full specification: the methodology paper on the site.</p>

<h2><span class="n">5</span>Data and reproducibility</h2>
<table class="kv"><tbody>{kv}</tbody></table>

<div class="cols"><div><h2><span class="n">6</span>Sources</h2>
<ul class="src">{sources}</ul></div>
<div><h2><span class="n">7</span>References</h2>
<ol class="refs">{refs}</ol></div></div>

<p class="disclaimer"><b>Important information.</b> {disc} The universe was fixed in 2020, so results computed before then are subject to survivorship bias [5], and any rule selected on historical data may look better than it is [6]; the published record, which starts with the January 2027 list, is the evidence that matters. Returns are before transaction costs and taxes.</p>
</section>
</body></html>""".format(
        css=CSS, title=esc(title), holding=esc(holding), asof=date_text(man["as_of"]), gen=date_text(man["generated_at"]),
        site=esc(SITE_URL.replace("https://", "")), bret=pct(sig["benchmark_return_in_as_of_month"]),
        rankby="Down capture" if regime == "down" else "Up capture", ranked=ranked,
        elig=man["universe"]["eligible"], nuni=n_universe,
        nchk=xc.get("series_confirmed", xc["series_compared"] - len(xc["series_flagged"])),
        nchk_all=xc["series_compared"] + xc["series_without_secondary_data"] + xc.get("series_insufficient_history", 0),
        n=len(man["picks"]), rows=rows,
        svg=svg_inline(f), months=f["months"], fasof=date_text(f["as_of"]),
        s_eq=sh["equal"], s_mx=sh["max_sharpe"], s_mv=sh["min_var"], s_mk=sh["market"], track=track, kv=kv_rows,
        sources="".join("<li><b>{}.</b> {}</li>".format(k, v) for k, v in SOURCES),
        refs="".join("<li>{}</li>".format(r) for r in REFERENCES), disc=esc(brand.DISCLAIMER))


def chrome():
    for c in [os.environ.get("CHROME"), "google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
              "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]:
        if c and (shutil.which(c) or os.path.exists(c)):
            return shutil.which(c) or c
    return None


def page_count(pdf_bytes):
    return len(re.findall(rb"/Type\s*/Page(?!s)", pdf_bytes))


def render_pdf(man, hist, f, n_universe, out):
    """Write the report to `out`. Returns the number of pages, or None when Chrome is missing."""
    exe = chrome()
    if not exe:
        print("report: Chrome not found (set CHROME); PDF skipped")
        return None
    with tempfile.TemporaryDirectory() as tmp:
        page = os.path.join(tmp, "report.html")
        open(page, "w", encoding="utf-8").write(build_html(man, hist, f, n_universe))
        pdf = os.path.join(tmp, "report.pdf")
        subprocess.run([exe, "--headless=new", "--disable-gpu", "--no-sandbox", "--no-pdf-header-footer",
                        "--virtual-time-budget=15000", "--print-to-pdf=" + pdf, "file://" + page],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
        data = open(pdf, "rb").read()
    open(out, "wb").write(data)
    n = page_count(data)
    print("report: wrote {} ({} pages)".format(out, n))
    if n > MAX_PAGES:
        print("report: WARNING, {} pages; the layout is meant to fit {}".format(n, MAX_PAGES))
    return n
