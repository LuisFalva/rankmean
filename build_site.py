# -*- coding: utf-8 -*-
"""
Public GitHub Pages site (docs/ folder), with the same design as the interactive
frontier page.

    python build_site.py

- index.html: the latest list in track/ (or a notice if there is none yet) and the archive.
- YYYY-MM.html: one page per monthly publication.
- frontier.html: the interactive efficient frontier (once prices are available).
Everything comes from track/ and the prices; docs/ is rebuilt from scratch every time.
With RANKMEAN_PRELIMINARY="text", a preliminary-data notice is shown.
"""

import datetime as dt
import glob
import html as html_lib
import json
import os
import re
import re
import shutil

import markdown
import pandas as pd

import capture_model
from brand import DISCLAIMER, MONTHS

DOCS = "docs"
REPO = "https://github.com/LuisFalva/rankmean"
PRELIMINARY = os.environ.get("RANKMEAN_PRELIMINARY", "").strip()

# Site navigation, shared by every page (the frontier page gets it injected).
NAV_CSS = """
.site-nav { display: flex; flex-wrap: wrap; gap: 10px 22px; align-items: center; padding-bottom: 16px; border-bottom: 1px solid var(--line); }
.site-nav .brand { font: 700 13px var(--display); letter-spacing: .1em; text-transform: uppercase; color: var(--fg); text-decoration: none; margin-right: auto; }
.site-nav .links { display: flex; flex-wrap: wrap; gap: 6px 8px; }
.site-nav .links a { display: inline-flex; align-items: center; min-height: 36px; padding: 6px 10px; border-radius: 999px;
  color: var(--muted); text-decoration: none; font-size: 14px; transition: color .15s ease, background-color .15s ease; }
.site-nav .links a:hover, .site-nav .links a[aria-current="page"] { color: var(--fg); background: var(--grid); }
.site-nav .links a[aria-current="page"] { font-weight: 600; }
.site-nav .links a:focus-visible { outline: 2px solid var(--focus); outline-offset: 2px; }
.site-nav .links a.gh { display: inline-flex; align-items: center; gap: 6px; }
.site-nav .links a.gh svg { flex: none; }
.menu-btn { display: none; }
@media (max-width: 1100px) {
  /* Smaller than a laptop: the tabs move into a hamburger menu. */
  .site-nav { gap: 0; padding-bottom: 12px; }
  .menu-btn { display: inline-grid; place-items: center; width: 40px; height: 40px; margin: -4px -6px -4px 0; border: 1px solid var(--line);
    border-radius: 10px; background: var(--surface); color: var(--fg); cursor: pointer; }
  .menu-btn span { display: block; width: 16px; height: 1.6px; background: currentColor; border-radius: 2px; transition: transform .2s ease, opacity .2s ease; }
  .menu-btn i { display: grid; gap: 4px; }
  .site-nav.open .menu-btn i span:nth-child(1) { transform: translateY(5.6px) rotate(45deg); }
  .site-nav.open .menu-btn i span:nth-child(2) { opacity: 0; }
  .site-nav.open .menu-btn i span:nth-child(3) { transform: translateY(-5.6px) rotate(-45deg); }
  .menu-btn:focus-visible { outline: 2px solid var(--focus); outline-offset: 2px; }
  .site-nav .links { flex-basis: 100%; flex-direction: column; flex-wrap: nowrap; gap: 0; overflow: hidden; max-height: 0; opacity: 0; visibility: hidden;
    transition: max-height .25s ease, opacity .2s ease, margin .25s ease, visibility 0s linear .25s; }
  .site-nav.open .links { max-height: 420px; opacity: 1; visibility: visible; margin-top: 12px; transition-delay: 0s; }
  .site-nav .links a { min-height: 44px; font-size: 15px; padding: 10px; border-top: 1px solid var(--line); border-radius: 8px; }
  .site-nav .links a[aria-current="page"] { color: var(--fg); background: var(--grid); border-left: 2px solid var(--list); font-weight: 600; }
}
@media (prefers-reduced-motion: reduce) { .site-nav .links, .menu-btn span { transition: none; } }
"""

NAV_JS = """
(function () {
  var nav = document.currentScript.previousElementSibling, btn = nav.querySelector(".menu-btn");
  btn.addEventListener("click", function () {
    var open = nav.classList.toggle("open"); btn.setAttribute("aria-expanded", String(open));
    btn.setAttribute("aria-label", open ? "Close menu" : "Open menu");
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && nav.classList.contains("open")) { btn.click(); btn.focus(); }
  });
})();
"""

STYLE = """
:root {
  --bg: #f7f8fb; --surface: #ffffff; --fg: #151a22; --muted: #5b6372; --faint: #9aa2b1; --line: #e2e6ee; --grid: #edf0f5;
  --list: #257de0; --market: #f47230; --minvar: #00b894; --focus: #257de0;
  --display: "Space Grotesk", "Helvetica Neue", Arial, sans-serif;
  --body: "Inter", "Helvetica Neue", Arial, sans-serif;
  --mono: "IBM Plex Mono", ui-monospace, Menlo, monospace;
}
@media (prefers-color-scheme: dark) {
  :root { --bg: #0f1217; --surface: #161a21; --fg: #edf0f5; --muted: #a0a8b6; --faint: #6b7381; --line: #262c36; --grid: #1d222a;
    --list: #338ced; --market: #e76624; --minvar: #00a888; --focus: #338ced; color-scheme: dark; }
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--fg); font: 15px/1.55 var(--body); }
.wrap { max-width: 1240px; margin: 0 auto; padding-block: 32px 56px; display: grid; gap: 28px;  /* same frame as the frontier page */
  padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)); }
.wrap > *, .card > *, .body-md > * { min-width: 0; }
code { overflow-wrap: anywhere; }  /* wide children (tables, the carousel) scroll inside, never widen the page */
a { color: var(--list); }
a:focus-visible, summary:focus-visible { outline: 2px solid var(--focus); outline-offset: 2px; }
.eyebrow { margin: 0; font-size: 12px; letter-spacing: .08em; text-transform: uppercase; color: var(--muted); font-weight: 600; }
h1 { margin: 0; font: 700 clamp(28px, 4.2vw, 44px)/1.08 var(--display); letter-spacing: -0.02em; text-wrap: balance; }
h2 { margin: 0; font: 700 19px/1.3 var(--display); letter-spacing: -0.01em; }
p { margin: 0; max-width: 68ch; }
.lede { color: var(--muted); font-size: 16px; }
.head { display: grid; gap: 10px; }
.card { background: var(--surface); border: 1px solid var(--line); border-radius: 12px; padding: 18px 20px; display: grid; gap: 12px; min-width: 0; }
.grid2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 20px; align-items: stretch; }   /* equal width and height */
.grid2 > .card { display: flex; flex-direction: column; gap: 12px; }
.grid2 .cta { margin-top: auto; }   /* button sits at the bottom of the card */
.table-wrap { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; font-size: 14px; }
th, td { padding: 8px 10px; border-bottom: 1px solid var(--line); text-align: left; }
td { font-variant-numeric: tabular-nums; }
th.r, td.r { text-align: right; }
td:not(:first-child), th:not(:first-child) { white-space: nowrap; }
th { color: var(--muted); font-weight: 600; font-size: 12.5px; }
/* Data tables: the same format as the efficient frontier page (style_tables marks them) */
table.data { font-size: 13.5px; }
table.data th, table.data td { padding: 9px 12px; border-bottom: 1px solid var(--line); white-space: nowrap; text-align: left; }
table.data .r { text-align: right; font-family: var(--mono); font-variant-numeric: tabular-nums; }
table.data thead th { font: 600 11px var(--body); letter-spacing: .07em; text-transform: uppercase; color: var(--muted); border-bottom: 1px solid var(--fg); }
table.data thead th.r { font-family: var(--body); }
table.data tbody tr:hover td { background: var(--grid); }
table.data .tick { font-family: var(--mono); font-weight: 500; }
table.data .name { color: var(--muted); }
table.data .neg { color: var(--neg); }
.body-md { display: grid; gap: 14px; }
.body-md h1 { display: none; }
.body-md h2 { margin-top: 10px; }
.methodology h1 { display: block !important; }
.methodology h2 { font-size: 18px; margin-top: 14px; }
.methodology h3 { font: 700 15px var(--display); margin: 8px 0 0; }
.methodology ul, .methodology ol { margin: 0; padding-left: 20px; display: grid; gap: 6px; }
.methodology li { max-width: 72ch; }
.methodology td { white-space: normal !important; }
code, pre { font-family: var(--mono); font-size: 13px; }
pre.mermaid { background: var(--surface); border: 1px solid var(--line); text-align: center; }
blockquote.alert { margin: 0; border-left: 3px solid var(--list); background: var(--grid); border-radius: 8px; padding: 10px 14px; }
blockquote.alert p { margin: 0; }
pre { background: var(--grid); border: 1px solid var(--line); border-radius: 8px; padding: 12px 14px; overflow-x: auto; margin: 0; }
.body-md img { max-width: 100%; height: auto; border: 1px solid var(--line); border-radius: 12px; background: #fff; }
.share-row { display: flex; gap: 18px; align-items: center; flex-wrap: wrap; }
.share-row img { width: 132px; height: auto; border: 1px solid var(--line); border-radius: 8px; flex: none; }
.share-row p { margin: 0 0 10px; color: var(--muted); font-size: 14px; max-width: 46ch; }
.btn { display: inline-block; font: 600 13.5px var(--body); color: var(--bg); background: var(--fg); border-radius: 999px; padding: 8px 16px; text-decoration: none; }
.btn:hover { opacity: .88; }
.status { max-width: none; font-size: 14px; color: var(--muted); border-left: 3px solid var(--line); padding: 2px 0 2px 12px; }
.status strong { color: var(--fg); }
.table-note { font-size: 13px; color: var(--muted); max-width: 92ch; margin-top: 10px; }
.record-scroll-hint { display: none; }
.btn.ghost { color: var(--fg); background: transparent; border: 1px solid var(--line); margin-left: 6px; }
figure.frontier { margin: 0; background: var(--surface); border: 1px solid var(--line); border-radius: 12px; padding: 18px 20px; display: grid; gap: 12px; min-width: 0; }
figure.frontier figcaption { color: var(--muted); font-size: 13px; }
svg.chart { display: block; width: 100%; max-width: 820px; height: auto; margin: 0 auto; }
svg.chart text { font-family: var(--body) !important; }
.archive { list-style: none; padding: 0; margin: 0; display: grid; }
.archive li { display: grid; grid-template-columns: minmax(130px, 180px) auto minmax(0, 1fr); gap: 4px 14px; align-items: baseline;
  padding: 9px 0; border-bottom: 1px solid var(--line); }
.archive li:last-child { border-bottom: 0; }
.archive li[hidden] { display: none; }   /* rows on other pages */
.archive { transition: opacity .18s ease, transform .18s ease; }
.archive.leaving { opacity: 0; transform: translateY(var(--shift, -8px)); }
.archive.entering { opacity: 0; transform: translateY(var(--shift, 8px)); transition: none; }
.archive li:nth-last-child(1 of :not([hidden])) { border-bottom: 0; }
.pager { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px 16px; padding-top: 12px; border-top: 1px solid var(--line); }
.pager-status { font-size: 13px; color: var(--muted); font-variant-numeric: tabular-nums; }
.pager-btns { display: flex; flex-wrap: wrap; gap: 6px; }
.pager-btns button { font: 500 13px var(--body); color: var(--fg); background: transparent; border: 1px solid var(--line); border-radius: 999px;
  min-width: 34px; height: 34px; padding: 0 12px; cursor: pointer; font-variant-numeric: tabular-nums; }
.pager-btns button:hover:not(:disabled) { border-color: var(--fg); }
.pager-btns button[aria-current="page"] { background: var(--fg); color: var(--bg); border-color: var(--fg); }
.pager-btns button:disabled:not([aria-current]) { opacity: .4; cursor: default; }
.pager-btns button:focus-visible { outline: 2px solid var(--focus); outline-offset: 2px; }
@media (prefers-reduced-motion: reduce) { .archive { transition: none; } }
.archive .res { color: var(--muted); font-size: 13.5px; font-variant-numeric: tabular-nums; }
.archive-intro { color: var(--muted); font-size: 14px; }
.archive-legend { display: flex; flex-wrap: wrap; gap: 6px 18px; font-size: 13px; color: var(--muted); }
.tag { display: inline-block; font: 600 11px/1 var(--body); letter-spacing: .04em; text-transform: uppercase; border-radius: 999px;
  padding: 4px 9px; border: 1px solid var(--line); white-space: nowrap; }
.tag.published { color: var(--minvar); border-color: var(--minvar); }
.tag.backtest { color: var(--muted); border-style: dashed; }
.banner { max-width: none; background: var(--surface); border: 1px dashed var(--line); border-radius: 10px; padding: 12px 14px; font-size: 14px; color: var(--muted); }
.banner strong { color: var(--fg); }
@media (max-width: 640px) {
  .archive li { grid-template-columns: minmax(0, 1fr) auto; }
  .archive .res { grid-column: 1 / -1; }
}
.notice { max-width: none; background: var(--surface); border: 1px solid var(--line); border-left: 3px solid var(--market); border-radius: 10px; padding: 12px 14px; font-size: 14px; color: var(--muted); }
.cta { display: inline-flex; align-items: center; gap: 8px; font-weight: 600; color: var(--fg); text-decoration: none; border: 1px solid var(--line); background: var(--surface); border-radius: 999px; padding: 8px 14px; width: fit-content; }
.cta:hover { border-color: var(--fg); }
/* News carousel */
.news { display: grid; gap: 14px; }
.news > *, .carousel { min-width: 0; }
.news-head { display: flex; flex-wrap: wrap; gap: 10px 16px; align-items: end; justify-content: space-between; }
.news-head p { color: var(--muted); font-size: 13.5px; }
.chips { display: flex; flex-wrap: wrap; gap: 6px; }
.chips button { font: 500 12.5px var(--body); color: var(--muted); background: var(--surface); border: 1px solid var(--line); border-radius: 999px; padding: 4px 11px; cursor: pointer; }
.chips button:focus-visible, .nav-btns button:focus-visible { outline: 2px solid var(--focus); outline-offset: 2px; }
.chips button[aria-pressed="true"] { color: var(--bg); background: var(--fg); border-color: var(--fg); }
.carousel { position: relative; }
.track { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(260px, 300px); gap: 14px; overflow-x: auto; scroll-snap-type: x mandatory; scroll-behavior: smooth; padding: 2px 2px 12px; scrollbar-width: thin; }
.story { scroll-snap-align: start; display: grid; grid-template-rows: auto auto 1fr auto; gap: 10px; min-height: 210px; background: var(--surface); border: 1px solid var(--line); border-radius: 12px; padding: 16px 16px 14px; color: var(--fg); text-decoration: none; position: relative; overflow: hidden; }
.story::before { content: ""; position: absolute; inset: 0 0 auto; height: 3px; background: var(--fg); opacity: .85; }
.story[hidden] { display: none; }
.story:hover { border-color: var(--fg); }
.story:focus-visible { outline: 2px solid var(--focus); outline-offset: 2px; }
.story .outlet { font: 700 15px/1.2 var(--display); letter-spacing: -0.01em; }
.story .meta { display: flex; gap: 8px; align-items: center; font-size: 12px; color: var(--muted); }
.story .tick { font: 500 11.5px var(--mono); border: 1px solid var(--line); border-radius: 4px; padding: 1px 6px; color: var(--fg); }
.story .headline { font-size: 15px; line-height: 1.4; font-weight: 500; display: -webkit-box; -webkit-line-clamp: 4; -webkit-box-orient: vertical; overflow: hidden; }
.story .read { font-size: 12.5px; color: var(--list); font-weight: 600; }
.nav-btns { display: flex; gap: 6px; }
.nav-btns button { width: 34px; height: 34px; border-radius: 50%; border: 1px solid var(--line); background: var(--surface); color: var(--fg); cursor: pointer; font-size: 16px; }
.nav-btns button:hover { border-color: var(--fg); }
@media (prefers-reduced-motion: reduce) { .track { scroll-behavior: auto; } }
footer p { max-width: none; }
footer { padding-top: 16px; border-top: 1px solid var(--line); font-size: 12.5px; color: var(--muted); display: grid; gap: 6px; }
@media (min-width: 1240px) { footer { font-size: 11.5px; } footer p:first-child { white-space: nowrap; } }
@media (max-width: 820px) { .grid2 { grid-template-columns: minmax(0, 1fr); } }
@media (max-width: 820px) { .record-scroll-hint { display: block; margin-top: 6px; font-size: 11.5px; } }
@media (max-width: 640px) {
  .wrap { gap: 22px; padding-block: 16px 40px; }
  .card { padding: 15px 15px; }
  .lede { font-size: 15px; }
  th, td { padding: 7px 8px; font-size: 13.5px; }
  .body-md td, .body-md th { white-space: nowrap; }   /* month names stay on one line; the table scrolls */
  table.data.capture-table { table-layout: fixed; }
  table.data.capture-table th, table.data.capture-table td { padding: 8px 4px; }
  table.data.capture-table th:nth-child(1), table.data.capture-table td:nth-child(1) { width: 9%; }
  table.data.capture-table th:nth-child(2), table.data.capture-table td:nth-child(2) { width: 15%; }
  table.data.capture-table th:nth-child(3), table.data.capture-table td:nth-child(3) { width: 41%; white-space: normal; }
  table.data.capture-table th:nth-child(4), table.data.capture-table td:nth-child(4),
  table.data.capture-table th:nth-child(5), table.data.capture-table td:nth-child(5) { width: 17.5%; }
  table.data.capture-table th:nth-child(4), table.data.capture-table th:nth-child(5) { white-space: normal; font-size: 10px; letter-spacing: .03em; }
  .chips button { padding: 7px 13px; font-size: 13px; }
  .track { grid-auto-columns: 82%; gap: 12px; }
  .story { min-height: 190px; }
  .nav-btns { display: none; }   /* swipe on touch screens */
  .news-head p { font-size: 13px; }
  footer { font-size: 12px; }
}
"""

ICONS = ('<link rel="icon" href="favicon.svg?v=2" type="image/svg+xml">'
         '<link rel="icon" href="favicon-32.png?v=2" type="image/png" sizes="32x32">'
         '<link rel="apple-touch-icon" href="apple-touch-icon.png?v=2">'
         '<meta name="theme-color" content="#0f1217">')

FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
         '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500'
         '&family=Inter:wght@400;500;600&family=Space+Grotesk:wght@500;700&display=swap">')


def month_name(slug):
    y, m = slug.split("-")
    return "{} {}".format(MONTHS[int(m) - 1], y)


def notice():
    return '<p class="notice">{}</p>'.format(PRELIMINARY) if PRELIMINARY else ""


def status_note():
    """What the list is, and is not, said plainly on the home page."""
    return ('<p class="status"><strong>What this is.</strong> A transparent, reproducible experiment and an educational tool, '
            'not an investment signal. In the backtest the list beats its own universe at equal weights by about 3 percentage '
            'points a year, an advantage not yet distinguishable from chance (<a href="methodology.html">methodology</a>, Table 3). '
            'The published record, measured from the day each list appears, starts in January 2027.</p>')


# GitHub mark (Octicons, MIT), drawn in the link's text color.
GITHUB_MARK = ('<svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true" focusable="false">'
               '<path fill="currentColor" d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49'
               '-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87'
               ' 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21'
               ' 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82'
               ' 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8'
               'c0-4.42-3.58-8-8-8z"/></svg>')


def nav_html(current, has_frontier):
    links = [("index.html", "This month's list")]
    if has_frontier:
        links.append(("frontier.html", "Efficient frontier"))
    links += [("methodology.html", "Methodology"), ("index.html#archive", "Archive"), (REPO, "Source")]
    items = "".join('<a href="{}"{}{}>{}</a>'.format(
        h, ' aria-current="page"' if h == current else "", ' class="gh"' if h == REPO else "",
        (GITHUB_MARK + t) if h == REPO else t) for h, t in links)
    return ('<nav class="site-nav" aria-label="Site"><a class="brand" href="index.html">rankmean</a>'
            '<button type="button" class="menu-btn" aria-expanded="false" aria-controls="site-links" aria-label="Open menu">'
            '<i><span></span><span></span><span></span></i></button>'
            '<div class="links" id="site-links">{}</div></nav><script>{}</script>').format(items, NAV_JS)


QUOTE_URL = "https://finance.yahoo.com/quote/{}"
TICKER_CSS = ("a.ticker { color: inherit; text-decoration: none; border-bottom: 1px dotted var(--muted); }"
              "a.ticker:hover, a.ticker:focus-visible { color: var(--list); border-bottom-color: currentColor; }")


def ticker_link(sym):
    """A ticker linked to its public quote page (prices, profile, news)."""
    e = html_lib.escape(sym)
    return '<a class="ticker" href="{}" target="_blank" rel="noopener noreferrer" title="{} on Yahoo Finance">{}</a>'.format(
        QUOTE_URL.format(e), e, e)


def link_tickers(html):
    """Link every table cell that holds exactly one ticker of the universe or the benchmark."""
    from fetch_data import SYMBOLS
    known = set(SYMBOLS.values())
    return re.sub(r"<td>([A-Z][A-Z.\-]{0,9})</td>",
                  lambda m: "<td>{}</td>".format(ticker_link(m.group(1))) if m.group(1) in known else m.group(0), html)


def style_tables(html):
    """Give every data table the format of the efficient frontier page: class "data", numeric cells
    right-aligned in the monospace face, tickers in monospace and names muted."""
    html = html.replace("<table>", '<table class="data">')
    html = re.sub(r'<(td|th) style="text-align: right;">', r'<\1 class="r">', html)
    html = re.sub(r'<td>(<a class="ticker"[^<]*</a>)</td>\s*<td>', r'<td class="tick">\1</td><td class="name">', html)
    # A name equal to its ticker (GSK) is text, not a second link.
    html = re.sub(r'<td class="name"><a class="ticker"[^>]*>([^<]*)</a></td>', r'<td class="name">\1</td>', html)
    return html


def page(title, body, current, has_frontier):
    body = link_tickers(body)
    if current != "methodology.html":  # the paper keeps its scientific table format
        body = style_tables(body)
    nav = nav_html(current, has_frontier)
    return """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{title}</title>
<meta name="description" content="A monthly list of stocks and ETFs ranked by how they behave against the global market in rising and falling months, with a public track record.">
{icons}{fonts}<style>{style}{nav_css}{ticker_css}</style></head>
<body><div class="wrap">
{nav}
{body}
<footer><p>{disc}</p><p>Every list is recorded with its date in <a href="{repo}/blob/master/track/picks.csv">track/picks.csv</a> and is never rewritten. Each publication links to the exact code and data fingerprint that produced it. <a href="methodology.html">Methodology</a> · <a href="{repo}">Source code and tests</a> · <a href="{repo}/actions/workflows/tests.yml">Test runs</a> · <a href="{repo}/commits/master">Change history</a></p></footer>
</div></body></html>
""".format(title=title, icons=ICONS, fonts=FONTS, style=STYLE, nav_css=NAV_CSS, ticker_css=TICKER_CSS, nav=nav, repo=REPO, body=body, disc=DISCLAIMER)


def inline_frontier(html, md_path):
    """Swap the frontier PNG (kept for sharing and the record) for the theme-aware SVG drawn at
    publication, when there is one, so the chart follows the site's fonts and light or dark mode."""
    slug = os.path.basename(md_path)[:-3]
    svg_path = os.path.join("track", slug + "-frontier.svg")
    m = re.search(r'<p><img alt="[^"]*" src="track/{}-frontier\.png" ?/?></p>'.format(re.escape(slug)), html)
    if not m or not os.path.exists(svg_path):
        return html
    caption = ""
    manifest = os.path.join("track", slug + ".json")
    if os.path.exists(manifest):
        mf = json.load(open(manifest, encoding="utf-8"))
        caption = "<figcaption>Last {} months to {} · long only · expected returns estimated from the past</figcaption>".format(
            mf.get("parameters", {}).get("frontier_window_months", 60), mf.get("as_of", ""))
    figure = '<figure class="frontier">{}{}</figure>'.format(caption, open(svg_path, encoding="utf-8").read())
    return html[:m.start()] + figure + html[m.end():]


def render_month(path):
    text = open(path, encoding="utf-8").read()
    text = re.sub(r"\]\((?!https?://|track/)", "](track/", text)  # images live in docs/track/
    text = re.sub(r"^\*([^*].*)\*\s*$", "", text, flags=re.M)  # the disclaimer goes in every page footer
    html = markdown.markdown(text, extensions=["tables"])
    html = inline_frontier(html, path)
    html = html.replace("<table>", '<div class="table-wrap"><table>').replace("</table>", "</table></div>")
    return '<div class="body-md">{}</div>'.format(html)


def pct2(x):
    if x != x:  # NaN
        return "—"
    s = "{:+.2f}%".format(x * 100).replace("-", "−")
    return '<span class="neg">{}</span>'.format(s) if x < 0 else s


def day_text(ts):
    return "{} {}".format(pd.Timestamp(ts).strftime("%b"), pd.Timestamp(ts).day)


def record_section(rec, months):
    """The published track record, recomputed on every build from track/picks.csv and daily prices
    (track.py): each list from the first close after its publication to the first close after the next."""
    import publish
    note = ("Each list is measured as a follower could have earned it: from the first U.S. close after it was published "
            "to the first close after the next list, against the universe at equal weights (the fair comparison), "
            "ACWI and ACWX over the same days. Dividends included, before transaction costs.")
    if rec.empty:
        if not months:
            return ""
        return ('<section class="card" id="record"><h2>Track record</h2><p>{} The first result appears when the first '
                'list\'s holding window closes, about a month after it was published.</p></section>').format(note)
    keys, labels = publish.RECORD_KEYS, publish.RECORD_LABELS
    head = "".join('<th class="r">{}</th>'.format(labels[k]) for k in keys)
    body = ""
    for _, r in rec.iterrows():
        incomplete = r[keys].isna().any()
        mark = ("" if r["final"] else " †") + (" ‡" if incomplete else "")
        body += '<tr><td>{}{}</td><td class="name">{} → {}</td>{}</tr>'.format(
            month_name(str(r["period"])), mark, day_text(r["entry"]), day_text(r["exit"]),
            "".join('<td class="r">{}</td>'.format(pct2(r[k])) for k in keys))
    acc = (1 + rec[keys]).prod(min_count=len(rec)) - 1
    body += '<tr><td><strong>Cumulative</strong></td><td class="name">{} lists</td>{}</tr>'.format(
        len(rec), "".join('<td class="r"><strong>{}</strong></td>'.format(pct2(acc[k])) for k in keys))
    for name, fn in [("Sharpe", publish.sharpe), ("Sortino", publish.sortino)]:
        ratios = publish.ratios_of(rec, fn)
        if ratios:
            body += '<tr><td>{} (annualized)</td><td></td>{}</tr>'.format(name, "".join('<td class="r">{}</td>'.format(x) for x in ratios))
    extra = ""
    if not rec["final"].all():
        extra += " † Provisional: the window closes at the next trading close."
    if rec[keys].isna().any().any():
        extra += " ‡ Incomplete: at least one adjusted price is missing; affected returns and cumulative figures are withheld, not reweighted."
    if len(rec) < publish.MIN_MONTHS_RATIOS:
        extra += " Sharpe and Sortino ratios are reported once the record reaches {} lists.".format(publish.MIN_MONTHS_RATIOS)
    return ('<section class="card" id="record"><h2>Track record</h2><p class="table-note">{}{}'
            '<span class="record-scroll-hint"> Swipe or scroll horizontally to view all four return columns.</span></p>'
            '<div class="table-wrap"><table><thead><tr><th>List</th><th>Held</th>{}</tr></thead><tbody>{}</tbody></table></div>'
            '</section>').format(note, extra, head, body)


def month_result(rec, slug):
    """One line on a month's page: how that list did over its holding window."""
    import publish
    if rec.empty:
        return ""
    row = rec[rec["period"].astype(str) == slug]
    if row.empty:
        return ""
    r = row.iloc[0]
    parts = " · ".join("{} <strong>{}</strong>".format(publish.RECORD_LABELS[k], pct2(r[k])) for k in publish.RECORD_KEYS)
    status = "" if r["final"] else " (provisional, to the latest close)"
    if r[publish.RECORD_KEYS].isna().any():
        status += " (incomplete: missing adjusted prices; return withheld)"
    return ('<section class="card"><h2>Result</h2><p>Held from the close of {} to the close of {}{}: {}</p></section>'
            .format(pd.Timestamp(r["entry"]).strftime("%B %-d, %Y"), pd.Timestamp(r["exit"]).strftime("%B %-d, %Y"), status, parts))


def capture_note(sym, up, down):
    """One line under every capture table, read with the first name on the list as the example."""
    sym = html_lib.escape(sym)
    return ('<p class="table-note"><strong>How to read it.</strong> Up capture {u:.2f} means {s} has typically risen about '
            '{u:.2f}% when the market rose 1%; down capture {d:.2f}, that it has typically fallen about {d:.2f}% when the '
            'market fell 1%. Higher up capture keeps up in rises; lower down capture protects in falls, and a negative '
            'value means it tended to rise while the market fell. Medians of past months only, not a forecast.</p>'
            .format(s=sym, u=up, d=down))


def reproducibility(slug):
    """Audit card from track/YYYY-MM.json: code commit, data fingerprint, regime and capture values."""
    path = "track/{}.json".format(slug)
    if not os.path.exists(path):
        return ""
    m = json.load(open(path, encoding="utf-8"))
    esc = html_lib.escape
    commit = m["code"]["commit"]
    code = ('<a href="{}"><code>{}</code></a>'.format(esc(m["code"]["url"]), esc(commit[:12])) if commit else "not recorded")
    if m["code"].get("uncommitted_changes"):
        code += " (with uncommitted changes)"
    rows = "".join('<tr><td class="r">{}</td><td>{}</td><td>{}</td><td class="r">{:.3f}</td><td class="r">{:.3f}</td></tr>'.format(
        p["rank"], esc(p["symbol"]), esc(p["name"]), p["up_capture"], p["down_capture"]) for p in m["picks"])
    return """<section class="card" id="audit"><h2>Reproduce this list</h2>
<p>Generated {gen} by code at commit {code}. Price data fingerprint (SHA-256): <code style="word-break:break-all">{sha}</code>, covering {first} to {last}. Risk-free rate: {rf}.</p>
<p>{xcheck}</p>
<p>The benchmark returned {bret} in the month to {asof}, a <strong>{regime}</strong> month, so the universe was ranked by {by}. {n} stocks were eligible.</p>
<div class="table-wrap"><table class="data capture-table"><thead><tr><th class="r">#</th><th>Ticker</th><th>Name</th><th class="r">Up capture</th><th class="r">Down capture</th></tr></thead><tbody>{rows}</tbody></table></div>
{note}
<p>{report}<a href="{repo}/blob/master/track/{slug}.json">Full manifest (JSON)</a> · <a href="{repo}/blob/master/documentation/OPERATIONS.md#reproducing-a-list">How to reproduce</a></p></section>""".format(
        note=capture_note(m["picks"][0]["symbol"], m["picks"][0]["up_capture"], m["picks"][0]["down_capture"]),
        report='<a href="track/{0}.pdf">Report (PDF)</a> · '.format(slug) if os.path.exists("track/{}.pdf".format(slug)) else "",
        gen=esc(m["generated_at"].replace("T", " ").replace("+00:00", " UTC")), code=code, sha=esc(m["data"]["prices_sha256"]),
        first=esc(m["data"]["first_month"]), last=esc(m["data"]["last_month"]), rf=esc(m["data"]["risk_free_rate"]),
        bret="{:+.2%}".format(m["signal"]["benchmark_return_in_as_of_month"]).replace("-", "−"), asof=esc(m["as_of"]), regime=esc(m["signal"]["regime"]),
        xcheck=esc(cross_check_text(m["data"].get("cross_check"))),
        by=esc(m["signal"]["ranked_by"]), n=m["universe"]["eligible"], rows=rows, repo=REPO, slug=slug)


def cross_check_text(x):
    if not x:
        return "Second-source cross-check: not recorded."
    missing = x.get("series_without_secondary_data", 0)
    insufficient = x.get("series_insufficient_history", 0)
    threshold = x.get("thresholds", {}).get("minimum_overlapping_months", 24)
    if not x["series_compared"]:
        return ("Second-source cross-check against {}: no series compared, {} missing, {} with fewer than {} overlapping months; publication blocked."
                .format(x["secondary_source"], missing, insufficient, threshold))
    flagged = ", ".join(x["series_flagged"]) or "none"
    lowest = "unavailable" if x["lowest_correlation"] is None else "{:.3f}".format(x["lowest_correlation"])
    return ("Second-source cross-check against {}: {} series compared, {} missing, {} with fewer than {} overlapping months, "
            "lowest correlation {}, largest typical monthly gap {:.2f} percentage points; mismatches: {}."
            .format(x["secondary_source"], x["series_compared"], missing, insufficient, threshold,
                    lowest, x["largest_typical_gap_pp"], flagged))


PAPER = os.path.join("documentation", "METHODOLOGY.md")
KATEX = "https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/"

PAPER_CSS = """
/* Scientific article layout: ~66-character measure, first-line indents without paragraph
   spacing, justified text with hyphenation, captions above tables and below figures,
   bracketed references with hanging indents. */
.paper { --ink: #17191d; --ink2: #555b66; --rule: #17191d; --hair: #d9dce3; --link: #1d4f9c;
  max-width: 37.5rem; width: 100%; margin: 0 auto; font-family: "STIX Two Text", "Times New Roman", Times, serif;
  font-size: 18px; line-height: 1.55; color: var(--ink); font-variant-numeric: lining-nums; font-kerning: normal; }
@media (prefers-color-scheme: dark) { .paper { --ink: #e8e6e1; --ink2: #a9adb5; --rule: #e8e6e1; --hair: #2f343d; --link: #8ab4f8; } }
.paper a { color: var(--link); text-decoration: none; }
.paper a:hover { text-decoration: underline; }
.paper p { margin: 0; max-width: none; text-indent: 1.5em; text-align: justify; hyphens: auto; -webkit-hyphens: auto; widows: 2; orphans: 2; }
/* No indent at the start of a section, after a display, list, table or figure, or in captions. */
.paper h2 + p, .paper .eq + p, .paper .table-wrap + p, .paper ul + p, .paper ol + p,
.paper pre.mermaid + p, .paper .caption + p, .paper .caption, .paper .note, .paper li p, .paper .paper-head p,
.abstract p { text-indent: 0; }
.paper-head { text-align: center; padding: 10px 0 0; }
.paper-head h1 { font-family: inherit; font-weight: 600; font-size: clamp(24px, 3.6vw, 29px); line-height: 1.25; letter-spacing: 0; margin: 0 0 0.45em; text-wrap: balance; }
.paper-head .subtitle { font-style: italic; font-size: 17px; color: var(--ink); text-align: center; margin: 0 0 0.9em; }
.paper-head .byline { font-size: 15px; color: var(--ink2); text-align: center; }
.paper-head .byline a { color: inherit; text-decoration: underline; text-decoration-thickness: 0.5px; }
.abstract { margin: 2.2em 2.75em 0.5em; font-size: 16px; line-height: 1.5; }
.abstract h2 { text-align: center; font-weight: 600; font-size: 16px !important; letter-spacing: 0.02em; margin: 0 0 0.5em !important; }
.abstract p + p { margin-top: 0.65em; }
.abstract p:nth-last-of-type(-n+2) { text-align: left; }   /* keywords and JEL codes are not justified */
.paper h2 { font-family: inherit; font-weight: 600; font-size: 19px; line-height: 1.3; margin: 1.9em 0 0.55em; letter-spacing: 0; }
.paper ul, .paper ol { padding-left: 1.6em; margin: 0.5em 0 0.7em; }
.paper li { margin: 0.25em 0; text-align: justify; hyphens: auto; -webkit-hyphens: auto; padding-left: 0.15em; }
.paper code { font-family: var(--mono); font-size: 0.8em; }
.paper .eq { margin: 0.75em 0; overflow-x: auto; overflow-y: hidden; }
.paper .katex { font-size: 1.04em; }
.paper .katex-display { margin: 0; }
.paper .caption { font-size: 15px; line-height: 1.45; text-align: left; margin: 1.3em 0 0.45em; }
.paper .figure-caption { text-align: center; margin: 0.45em 0 1.2em; }
.paper .table-wrap { overflow-x: auto; margin: 0 0 1.2em; }
.paper table { border-collapse: collapse; width: 100%; font-size: 15.5px; line-height: 1.4; min-width: 0; }
.paper thead tr { border-top: 1.5px solid var(--rule); border-bottom: 0.75px solid var(--rule); }
.paper tbody tr:last-child { border-bottom: 1.5px solid var(--rule); }
.paper th, .paper td { border: 0; padding: 5px 9px; text-align: left; white-space: normal !important; font-size: inherit; color: var(--ink); vertical-align: baseline; }
.paper th { font-weight: 400; font-style: italic; }
.paper tbody tr:first-child td { padding-top: 7px; }
.paper tbody tr:last-child td { padding-bottom: 7px; }
.paper td.num, .paper th.num { text-align: right; font-variant-numeric: tabular-nums lining-nums; }
.paper pre.mermaid { background: transparent; border: 0; padding: 0; margin: 1.1em auto 0; text-align: center; overflow-x: auto; }
.paper .refs h2 { margin-bottom: 0.7em; }
.paper .refs ol { list-style: none; counter-reset: ref; padding: 0; margin: 0; font-size: 15px; line-height: 1.45; }
.paper .refs li { counter-increment: ref; position: relative; padding-left: 2.4em; margin: 0 0 0.5em; text-align: left; hyphens: manual; }
.paper .refs li::before { content: "[" counter(ref) "]"; position: absolute; left: 0; width: 2em; }
.paper .cite { text-decoration: none; }
.paper .note { font-size: 15px; color: var(--ink2); }
.paper-tools { display: flex; flex-wrap: wrap; justify-content: center; gap: 6px 18px; font-family: var(--body); font-size: 13px;
  margin: 2.6em 0 0 !important; text-indent: 0 !important; text-align: center !important; padding-top: 14px; border-top: 0.75px solid var(--hair); }
.paper-tools a { color: var(--muted); }
.paper pre.mermaid .cluster rect { fill: transparent !important; stroke: transparent !important; }
@media (max-width: 640px) {
  .paper { font-size: 16.5px; line-height: 1.5; }
  .paper p, .paper li { text-align: left; hyphens: manual; }
  .abstract { margin: 1.6em 0 0.5em; font-size: 15.5px; }
  .paper h2 { font-size: 18px; }
  .paper table { font-size: 14px; }
  .paper th, .paper td { padding: 4px 3px; }
}
/* Full-width layout: contents | text at reading measure | margin column. */
.paper-top .paper { max-width: 46rem; }
.paper-layout { display: grid; grid-template-columns: 200px minmax(0, 37.5rem) 220px; justify-content: space-between; gap: 40px; align-items: start; margin-top: 8px; }
.paper-layout .paper-body { max-width: none; margin: 0; }
.paper-layout .paper-body > h2:first-child { margin-top: 0.4em; }
.paper-toc, .paper-margin { position: sticky; top: calc(env(safe-area-inset-top, 0px) + 20px); font-family: var(--body); font-size: 13.5px; line-height: 1.45; }
.paper-toc h3, .paper-margin h3 { font: 600 11.5px var(--body); letter-spacing: .08em; text-transform: uppercase; color: var(--muted); margin: 0 0 10px; }
.paper-toc ol { list-style: none; padding: 0; margin: 0; display: grid; gap: 2px; border-left: 1px solid var(--line); }
.paper-toc a { display: block; padding: 4px 0 4px 12px; margin-left: -1px; border-left: 2px solid transparent; color: var(--muted); text-decoration: none; }
.paper-toc a:hover { color: var(--fg); }
.paper-toc a[aria-current] { color: var(--fg); border-left-color: var(--fg); }
.paper-margin { display: grid; gap: 22px; }
.margin-block { display: grid; gap: 8px; }
.cite-text { margin: 0; font-size: 13px; line-height: 1.5; color: var(--muted); max-width: none; overflow-wrap: anywhere; }
.paper-margin, .paper-toc { min-width: 0; }
.cite-text em { font-style: italic; }
.copy-cite { justify-self: start; font: 500 12.5px var(--body); color: var(--fg); background: transparent; border: 1px solid var(--line); border-radius: 999px; padding: 5px 12px; cursor: pointer; }
.copy-cite:hover { border-color: var(--fg); }
.doc-links { display: grid !important; gap: 6px !important; margin: 0 !important; padding: 0 !important; border: 0 !important; justify-content: start !important; text-align: left !important; font-size: 13.5px !important; }
.doc-links a { color: var(--muted); }
.doc-links a:hover { color: var(--fg); }
@media (max-width: 1180px) {
  .paper-layout { grid-template-columns: 190px minmax(0, 37.5rem); justify-content: center; gap: 36px; }
  .paper-margin { grid-column: 2; position: static; grid-template-columns: 1fr 1fr; gap: 24px; border-top: 0.75px solid var(--line); padding-top: 18px; }
}
@media (max-width: 860px) {
  .paper-layout { grid-template-columns: minmax(0, 1fr); }
  .paper-toc { display: none; }
  .paper-margin { grid-column: 1; grid-template-columns: 1fr; }
}
@media print {
  @page { margin: 2.5cm; }
  .paper-toc, .paper-margin { display: none !important; }
  .paper-layout { display: block; }
  .site-nav, footer, .paper-tools { display: none !important; }
  .paper { font-size: 11pt; max-width: none; --ink: #000; --ink2: #333; --rule: #000; --link: #000; }
  .paper h2 { break-after: avoid; }
  .paper .table-wrap, .paper .eq, .paper pre.mermaid { break-inside: avoid; }
  body { background: #fff !important; }
}
"""


def acwi_returns(index):
    """ACWI monthly returns from benchmarks.csv (fetch_data.py), aligned to `index`; None without data."""
    from fetch_data import BENCH_OUT
    if not os.path.exists(BENCH_OUT):
        return None
    b = pd.read_csv(BENCH_OUT, index_col=0, parse_dates=True)
    if "ACWI" not in b:
        return None
    r = b["ACWI"].pct_change(fill_method=None)
    r.index = r.index.to_period("M")
    return pd.Series(r.reindex(index.to_period("M")).values, index=index)


TRIALS = (10, 20)  # variants of the method tried so far: universe exclusions and documentation/EXPERIMENTS.md


def results_table():
    """Tables 2 and 3 of the paper: the backtest and its significance, recomputed on every build."""
    if not os.path.exists(model1_prices()):
        return '<p class="note">The backtest table appears here once the full price data set is loaded.</p>'
    import capture_model as cm
    import significance as sg
    res = cm.backtest(cm.load_prices(av=True))
    rf, has_rf = cm.load_rf(res["stocks"].index)
    port = res["port"]
    idx = port.index
    universe = res["universe"].loc[idx]
    cols = [("Top 10", port), ("Top 10, net of costs", res["port_net"]), ("Universe, equal weight", universe)]
    acwi = acwi_returns(idx)
    if acwi is not None and acwi.notna().all():
        cols.append(("ACWI", acwi))
    cols.append(("ACWX", res["bench"].loc[idx]))
    stats = {name: cm.stats(r, rf) for name, r in cols}
    rows = [("Annualized return", "annualized return", "{:.1%}"), ("Annualized volatility", "annualized volatility", "{:.1%}"),
            ("Sharpe ratio", "Sharpe", "{:.2f}"), ("Sortino ratio", "Sortino", "{:.2f}"), ("Maximum drawdown", "max drawdown", "{:.1%}")]
    head = "".join('<th class="num">{}</th>'.format(html_lib.escape(n)) for n, _ in cols)
    body = "".join("<tr><td>{}</td>{}</tr>".format(label, "".join(
        '<td class="num">{}</td>'.format(fmt.format(stats[n][key]).replace("-", "−")) for n, _ in cols)) for label, key, fmt in rows)
    caption = ("<strong>Table 2.</strong> Backtest, {} to {} ({} months), {}. Costs: {} basis points per side. "
               "The universe at equal weights is the fair comparison: it holds the same securities without the ranking. "
               "Results before 2020 carry survivorship bias (Section 10).").format(
        idx[0].strftime("%B %Y"), idx[-1].strftime("%B %Y"), len(idx),
        "risk-free rate from FRED TB3MS" if has_rf else "risk-free rate 0", cm.COST_BPS)
    if PRELIMINARY:
        caption += " Preliminary: computed on a partial universe."
    table2 = ('<p class="caption">{}</p><div class="table-wrap"><table><thead><tr><th></th>{}</tr></thead><tbody>{}</tbody>'
              '</table></div>').format(caption, head, body)

    net = res["port_net"].loc[idx]
    sig_rows = []
    for name, r in cols[2:]:
        t, gap = sg.paired_t(net, r)
        sig_rows.append("<tr><td>Top 10 net minus {}</td><td class=\"num\">{}</td><td class=\"num\">{:.2f}</td></tr>".format(
            html_lib.escape(name.lower() if name.startswith("Universe") else name), "{:+.1f} pp".format(gap * 100).replace("-", "−"), t))
    se = sg.sharpe_se(stats["Top 10, net of costs"]["Sharpe"], len(idx))
    ex = net - rf.loc[idx]
    dsr = " · ".join("{:.2f} with {} variants".format(sg.deflated_sharpe(ex, n), n) for n in TRIALS)
    table3 = ('<p class="caption"><strong>Table 3.</strong> Is the advantage distinguishable from luck? Paired t-statistic of the '
              'monthly difference (same months; |t| above about 2 is conventionally significant). Standard error of the net Sharpe '
              'ratio [10]: ±{:.2f}. Deflated Sharpe ratio [8], the probability that the net Sharpe is above zero after the '
              'variants tried: {}.</p><div class="table-wrap"><table><thead><tr><th></th><th class="num">Difference a year</th>'
              '<th class="num">t-statistic</th></tr></thead><tbody>{}</tbody></table></div>').format(se, dsr, "".join(sig_rows))
    return table2 + table3


def model1_prices():
    import capture_model
    return capture_model.PRICES


def paper_html():
    text = open(PAPER, encoding="utf-8").read()
    # Protect LaTeX from Markdown: display math, then inline math.
    maths = []

    def keep(tex, display):
        maths.append((tex.strip(), display))
        return "@@MATH{}@@".format(len(maths) - 1)

    text = re.sub(r"\$\$(.+?)\$\$", lambda m: "\n\n" + keep(m.group(1), True) + "\n\n", text, flags=re.S)
    text = re.sub(r"(?<![\\$])\$(?!\s)([^$\n]+?)(?<!\s)\$", lambda m: keep(m.group(1), False), text)
    # Links to other documents point to the repository.
    text = text.replace("](../CHANGELOG.md)", "]({}/blob/master/CHANGELOG.md)".format(REPO))
    text = re.sub(r"\]\(([A-Z]+\.md)\)", lambda m: "]({}/blob/master/documentation/{})".format(REPO, m.group(1)), text)
    text = text.replace("<!-- RESULTS -->", "@@RESULTS@@")
    html = markdown.markdown(text, extensions=["tables", "fenced_code"])

    def restore(m):
        tex, display = maths[int(m.group(1))]
        tex = html_lib.escape(tex, quote=False)
        return '<div class="eq">\\[{}\\]</div>'.format(tex) if display else "\\({}\\)".format(tex)

    html = re.sub(r"<p>\s*@@MATH(\d+)@@\s*</p>", restore, html)
    html = re.sub(r"@@MATH(\d+)@@", restore, html)
    html = html.replace("<p>@@RESULTS@@</p>", results_table())
    # Title block.
    html = re.sub(r"^<h1>(.*?)</h1>\s*<p><strong>(.*?)</strong></p>\s*<p>(.*?)</p>",
                  r'<header class="paper-head"><h1>\1</h1><p class="subtitle">\2</p><p class="byline">\3</p></header>', html, flags=re.S)
    # Abstract and references.
    html = re.sub(r"<h2>Abstract</h2>(.*?)(?=<h2>)", r'<section class="abstract"><h2>Abstract</h2>\1</section>', html, flags=re.S)
    html = re.sub(r"<h2>References</h2>\s*<ol>(.*?)</ol>", lambda m: '<section class="refs" id="references"><h2>References</h2><ol>{}</ol></section>'.format(
        "".join('<li id="ref-{}">{}'.format(i, li) for i, li in enumerate(m.group(1).split("<li>")[1:], 1))), html, flags=re.S)
    # Numbered citations link to the reference list.
    html = re.sub(r"(?<![\w>])\[(\d)\]", r'<a class="cite" href="#ref-\1">[\1]</a>', html)
    # Section anchors, captions, tables and figures.
    html = re.sub(r"<h2>(\d+)\. (.*?)</h2>", r'<h2 id="s\1">\1&ensp;\2</h2>', html)
    html = re.sub(r"<p><strong>(Table \d+\.)</strong>", r'<p class="caption"><strong>\1</strong>', html)
    html = re.sub(r"<p><strong>(Figure \d+\.)</strong>", r'<p class="caption figure-caption"><strong>\1</strong>', html)
    html = re.sub(r'<pre><code class="language-mermaid">(.*?)</code></pre>', r'<pre class="mermaid">\1</pre>', html, flags=re.S)
    html = html.replace("<table>", '<div class="table-wrap"><table>').replace("</table>", "</table></div>")
    return html


def paper_layout(html, tools):
    """Full-width layout: title and abstract across the top; below, a sticky table of contents,
    the text at reading measure, and a margin column with the citation and the technical documents."""
    head_end = html.index("</section>", html.index('<section class="abstract">')) + len("</section>")
    top, body = html[:head_end], html[head_end:]
    toc = "".join('<li><a href="#{}">{}</a></li>'.format(i, re.sub("<[^>]+>", "", t).replace("&ensp;", " "))
                  for i, t in re.findall(r'<h2 id="(s\d+)">(.*?)</h2>', body))
    toc += '<li><a href="#references">References</a></li>'
    cite = ("Vargas, L., Jaime, D., Jaime, J. C., &amp; Vargas, J. (2026). <em>A regime-conditional capture ranking "
            "for global equities: Methodology, publication protocol and validation of the rankmean monthly list</em>. "
            "https://luisfalva.github.io/rankmean/methodology.html")
    margin = ('<div class="margin-block"><h3>Cite this work</h3><p class="cite-text">{}</p>'
              '<button type="button" class="copy-cite" data-cite="{}">Copy citation</button></div>'
              '<div class="margin-block"><h3>Documents</h3>{}</div>').format(
        cite, html_lib.escape(re.sub("<[^>]+>", "", cite).replace("&amp;", "&")), tools.replace('class="paper-tools"', 'class="doc-links"'))
    return ('<div class="paper-top"><article class="paper paper-head-wrap">{top}</article></div>'
            '<div class="paper-layout"><nav class="paper-toc" aria-label="Contents"><h3>Contents</h3><ol>{toc}</ol></nav>'
            '<article class="paper paper-body">{body}</article>'
            '<aside class="paper-margin" aria-label="Citation and documents">{margin}</aside></div>'
            '<script>document.querySelectorAll(".copy-cite").forEach(function (b) {{ b.addEventListener("click", function () {{'
            ' var t = b.getAttribute("data-cite"); (navigator.clipboard ? navigator.clipboard.writeText(t) : Promise.reject())'
            '.then(function () {{ b.textContent = "Copied"; setTimeout(function () {{ b.textContent = "Copy citation"; }}, 1800); }})'
            '.catch(function () {{ var r = document.createRange(); r.selectNodeContents(b.previousElementSibling);'
            ' var sel = getSelection(); sel.removeAllRanges(); sel.addRange(r); }}); }}); }});'
            '(function () {{ var links = document.querySelectorAll(".paper-toc a"); var map = {{}};'
            ' links.forEach(function (a) {{ map[a.getAttribute("href").slice(1)] = a; }});'
            ' var io = new IntersectionObserver(function (es) {{ es.forEach(function (e) {{ if (e.isIntersecting) {{'
            ' links.forEach(function (a) {{ a.removeAttribute("aria-current"); }}); var a = map[e.target.id]; if (a) a.setAttribute("aria-current", "true"); }} }}); }},'
            ' {{ rootMargin: "0px 0px -70% 0px" }});'
            ' Object.keys(map).forEach(function (id) {{ var el = document.getElementById(id); if (el) io.observe(el); }}); }})();</script>'
            ).format(top=top, toc=toc, body=body, margin=margin)


def methodology_page(has_frontier):
    tools = ('<p class="paper-tools"><a href="{0}/blob/master/documentation/METHODOLOGY.md">Source (Markdown + LaTeX)</a>'
             '<a href="{0}/blob/master/documentation/ARCHITECTURE.md">Architecture</a>'
             '<a href="{0}/blob/master/documentation/DATA.md">Data</a>'
             '<a href="{0}/blob/master/documentation/VALIDATION.md">Validation</a>'
             '<a href="{0}/blob/master/documentation/EXPERIMENTS.md">Experiments</a>'
             '<a href="{0}/actions/workflows/tests.yml">Test runs</a></p>').format(REPO)
    head = ('<link rel="stylesheet" href="{k}katex.min.css">'
            '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=STIX+Two+Text:ital,wght@0,400;0,600;1,400&display=swap">'
            '<style>{css}</style>').format(k=KATEX, css=PAPER_CSS)
    scripts = ('<script defer src="{k}katex.min.js"></script>'
               '<script defer src="{k}contrib/auto-render.min.js" onload="renderMathInElement(document.body,'
               '{{delimiters:[{{left:\'\\\\[\',right:\'\\\\]\',display:true}},{{left:\'\\\\(\',right:\'\\\\)\',display:false}}],throwOnError:false}})"></script>'
               '<script src="https://cdn.jsdelivr.net/npm/mermaid@11.4.1/dist/mermaid.min.js"></script>'
               '<script>mermaid.initialize({{startOnLoad: true, securityLevel: "strict", theme: '
               'window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "neutral", '
               'themeVariables: {{fontFamily: "STIX Two Text, Times New Roman, serif", fontSize: "13.5px"}}, '
               'flowchart: {{useMaxWidth: true, nodeSpacing: 14, rankSpacing: 18, padding: 4, diagramPadding: 2}}}});</script>').format(k=KATEX)
    body = head + paper_layout(paper_html(), tools) + scripts
    return page("rankmean · Methodology", body, "methodology.html", has_frontier)


BACKTEST_MONTHS = 24  # simulated lists shown in the archive, before the first published one


def pct_text(x):
    return "{:+.1f}%".format(x * 100).replace("-", "−")


def backtest_entries(published):
    """Lists the current model would have chosen in past months, with the next month's result.
    Computed at build time from the current data; never written to track/picks.csv."""
    import capture_model as cm
    from fetch_data import SYMBOLS
    from publish import NAMES
    if not os.path.exists(cm.PRICES):
        return []
    res = cm.backtest(cm.load_prices(av=True))
    rank, stocks, bmk = res["rank_now"], res["stocks"], res["bmk"]
    first_real = min(published) if published else None
    entries = []
    for as_of in rank.index[-BACKTEST_MONTHS:]:
        slug = str(as_of.to_period("M") + 1)
        if first_real and slug >= first_real:
            continue  # from the first published list on, only real publications appear
        picks = cm.top_picks(rank.loc[:as_of])
        nxt = stocks.index[stocks.index > as_of]
        result = None
        if len(nxt) and nxt[0].to_period("M") == as_of.to_period("M") + 1:
            m = nxt[0]
            result = {"model": stocks.loc[m, picks].mean(), "benchmark": bmk.loc[m], "universe": stocks.loc[m].mean()}
        entries.append({
            "slug": slug, "as_of": as_of, "regime": "up" if bmk.loc[as_of] > 0 else "down", "result": result,
            "picks": [{"symbol": SYMBOLS[c], "name": NAMES.get(SYMBOLS[c], SYMBOLS[c]),
                       "up": float(res["up_capture"].at[as_of, c]), "down": float(res["down_capture"].at[as_of, c])} for c in picks],
        })
    return entries


def backtest_page(e, has_frontier):
    esc = html_lib.escape
    rows = "".join('<tr><td class="r">{}</td><td>{}</td><td>{}</td><td class="r">{:.3f}</td><td class="r">{:.3f}</td></tr>'.format(
        i, esc(p["symbol"]), esc(p["name"]), p["up"], p["down"]) for i, p in enumerate(e["picks"], 1))
    r = e["result"]
    result = ("<p>Simulated list <strong>{}</strong> · Global market (ACWX) <strong>{}</strong> · Universe, equal-weighted <strong>{}</strong></p>"
              .format(pct_text(r["model"]), pct_text(r["benchmark"]), pct_text(r["universe"])) if r else
              "<p>The month has not closed yet.</p>")
    body = """<p class="banner"><strong>Backtest.</strong> This list was not published at the time. It is what the current model,
run on today's data, would have chosen at the close of {asof}. Published lists are recorded in
<a href="{repo}/blob/master/track/picks.csv">track/picks.csv</a> and tagged <em>Published</em> in the archive.</p>
<header class="head"><p class="eyebrow">rankmean · backtest</p><h1>The {month} list <span class="tag backtest" style="vertical-align:middle">Backtest</span></h1></header>
<div class="body-md"><p>The market {moved} in the month to {asof}, so the universe was ranked by {by}.</p>
<div class="table-wrap"><table class="data capture-table"><thead><tr><th class="r">#</th><th>Ticker</th><th>Name</th><th class="r">Up capture</th><th class="r">Down capture</th></tr></thead>
<tbody>{rows}</tbody></table></div>
{note}
<h2>{month} result</h2>{result}
<p><a href="methodology.html">How the list is built</a> · <a href="index.html#archive">Back to the archive</a></p></div>""".format(
        note=capture_note(e["picks"][0]["symbol"], e["picks"][0]["up"], e["picks"][0]["down"]),
        asof=e["as_of"].strftime("%B %-d, %Y"), repo=REPO, month=month_name(e["slug"]), rows=rows, result=result,
        moved="rose" if e["regime"] == "up" else "fell",
        by="up capture (higher is better)" if e["regime"] == "up" else "down capture (lower is better)")
    return page("rankmean · {} (backtest)".format(month_name(e["slug"])), body, "backtest-{}.html".format(e["slug"]), has_frontier)


# Archive pagination: 10 rows per page, cross-fade between pages, fixed height while switching.
PAGER_JS = """
(function () {
  var list = document.getElementById("archive-list"); if (!list) return;
  var rows = Array.prototype.slice.call(list.children), per = 10, pages = Math.ceil(rows.length / per), page = 0;
  if (pages < 2) return;
  var pager = list.parentNode.querySelector(".pager"), status = pager.querySelector(".pager-status"),
      btns = pager.querySelector(".pager-btns"), reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  function button(label, target, opts) {
    var b = document.createElement("button"); b.type = "button"; b.textContent = label; b.className = opts && opts.num ? "num" : "step";
    if (opts && opts.aria) b.setAttribute("aria-label", opts.aria);
    if (target === page && opts && opts.num) b.setAttribute("aria-current", "page");
    b.disabled = target < 0 || target >= pages || (opts && opts.num && target === page);
    b.addEventListener("click", function () { go(target); }); return b;
  }
  function render() {
    rows.forEach(function (r, i) { r.hidden = Math.floor(i / per) !== page; });
    status.textContent = (page * per + 1) + "\u2013" + Math.min((page + 1) * per, rows.length) + " of " + rows.length;
    btns.innerHTML = "";
    btns.appendChild(button("\u2190 Previous", page - 1, { aria: "Previous page" }));
    for (var i = 0; i < pages; i++) btns.appendChild(button(String(i + 1), i, { num: true, aria: "Page " + (i + 1) }));
    btns.appendChild(button("Next \u2192", page + 1, { aria: "Next page" }));
  }
  function go(target) {
    if (target === page || target < 0 || target >= pages) return;
    if (reduce) { page = target; render(); return; }
    var dir = target > page ? 1 : -1;
    list.style.minHeight = list.offsetHeight + "px";           // keep the card height while rows change
    list.classList.add("leaving"); list.style.setProperty("--shift", (-8 * dir) + "px");
    setTimeout(function () {
      page = target; render();
      list.style.setProperty("--shift", (8 * dir) + "px"); list.classList.remove("leaving"); list.classList.add("entering");
      void list.offsetHeight;                                     // apply the start state, then animate in
      setTimeout(function () { list.classList.remove("entering"); }, 20);
      setTimeout(function () { list.style.minHeight = ""; }, 260);
    }, 180);
  }
  pager.hidden = false; render();
})();
"""


def archive_section(months, backtests):
    """One archive: real publications tagged Published, simulated lists tagged Backtest."""
    rows = []
    results = {}
    for m in months:  # results of published lists, from the track record of the latest publication
        rows.append((m, '<a href="{0}.html">{1}</a>'.format(m, month_name(m)), '<span class="tag published">Published</span>', ""))
    for e in backtests:
        r = e["result"]
        res = ("List {} · ACWX {}".format(pct_text(r["model"]), pct_text(r["benchmark"])) if r else "Month in progress")
        rows.append((e["slug"], '<a href="backtest-{0}.html">{1}</a>'.format(e["slug"], month_name(e["slug"])),
                     '<span class="tag backtest">Backtest</span>', res))
    rows.sort(key=lambda r: r[0], reverse=True)
    items = "".join('<li>{}{}<span class="res">{}</span></li>'.format(a, t, res) for _, a, t, res in rows) or "<li>No lists yet.</li>"
    intro = ('<p class="archive-intro">Every list, newest first. <em>Published</em> lists were recorded on the date shown and are never '
             'rewritten. <em>Backtest</em> lists were not published at the time: they show what the current model would have chosen, '
             'computed on today\'s data.</p>' if backtests else "")
    pager = ('<div class="pager" hidden><span class="pager-status" aria-live="polite"></span>'
             '<div class="pager-btns" role="group" aria-label="Archive pages"></div></div>')
    return ('<section class="card" id="archive"><h2>Archive</h2>{}<ul class="archive" id="archive-list">{}</ul>{}</section>'
            '<script>{}</script>').format(intro, items, pager, PAGER_JS)


def month_head(slug):
    return ('<header class="head"><p class="eyebrow">rankmean · monthly list</p><h1>The {} list</h1></header>'
            .format(month_name(slug)))


NEWS = os.path.join("news", "news.json")


def news_section():
    """Carousel of recent headlines about the companies on the list (from fetch_news.py)."""
    if not os.path.exists(NEWS):
        return ""
    d = json.load(open(NEWS, encoding="utf-8"))
    items = d.get("items", [])
    if not items:
        return ""
    esc = html_lib.escape
    fetched = dt.datetime.fromisoformat(d["fetched_at"])
    cards = []
    for i in items:
        when = dt.datetime.fromisoformat(i["published"])
        cards.append(
            '<a class="story" href="{url}" target="_blank" rel="noopener noreferrer" data-ticker="{t}">'
            '<span class="outlet">{outlet}</span>'
            '<span class="meta"><span class="tick">{t}</span><time datetime="{iso}">{date}</time></span>'
            '<span class="headline">{title}</span>'
            '<span class="read">Read on {outlet} ↗</span></a>'.format(
                url=esc(i["url"]), t=esc(i["ticker"]), outlet=esc(i["outlet"]), iso=esc(i["published"]),
                date="{} {}, {}".format(MONTHS[when.month - 1][:3], when.day, when.year), title=esc(i["title"])))
    tickers = [t for t in d["tickers"] if any(i["ticker"] == t for i in items)]
    chips = '<button type="button" aria-pressed="true" data-filter="">All</button>' + "".join(
        '<button type="button" aria-pressed="false" data-filter="{0}">{0}</button>'.format(esc(t)) for t in tickers)
    outlets = ", ".join(d["outlets"][:-1]) + " and " + d["outlets"][-1]
    return """<section class="news" id="news" aria-labelledby="news-title">
<div class="news-head"><div style="display:grid;gap:6px"><h2 id="news-title">In the news</h2>
<p>Recent coverage of the companies on the list, only from {outlets}. Headlines link to the publisher; some require a subscription. Updated {updated}.</p></div>
<div class="nav-btns"><button type="button" id="news-prev" aria-label="Previous headlines">←</button><button type="button" id="news-next" aria-label="Next headlines">→</button></div></div>
<div class="chips" role="group" aria-label="Filter by ticker">{chips}</div>
<div class="carousel"><div class="track" id="news-track" tabindex="0" aria-label="Headlines">{cards}</div></div>
</section>
<script>
(function () {{
  var track = document.getElementById("news-track");
  function step(dir) {{ track.scrollBy({{ left: dir * Math.max(track.clientWidth * 0.85, 280), behavior: "smooth" }}); }}
  document.getElementById("news-prev").addEventListener("click", function () {{ step(-1); }});
  document.getElementById("news-next").addEventListener("click", function () {{ step(1); }});
  document.querySelectorAll(".chips button").forEach(function (b) {{
    b.addEventListener("click", function () {{
      var f = b.getAttribute("data-filter");
      document.querySelectorAll(".chips button").forEach(function (x) {{ x.setAttribute("aria-pressed", String(x === b)); }});
      track.querySelectorAll(".story").forEach(function (c) {{ c.hidden = !!f && c.getAttribute("data-ticker") !== f; }});
      track.scrollTo({{ left: 0 }});
    }});
  }});
}})();
</script>""".format(outlets=esc(outlets), updated="{} {}, {}".format(MONTHS[fetched.month - 1], fetched.day, fetched.year),
                     chips=chips, cards="".join(cards))


def frontier_page():
    import frontier_viz
    tmp = os.path.join(DOCS, "_frontier.html")
    frontier_viz.build(tmp)
    content = open(tmp, encoding="utf-8").read()
    os.remove(tmp)
    nav = "<style>{}{}</style>".format(NAV_CSS, TICKER_CSS) + nav_html("frontier.html", True)
    if PRELIMINARY:
        nav += ('<p style="margin:0;background:var(--surface);border:1px solid var(--line);border-left:3px solid var(--market);'
                'border-radius:10px;padding:12px 14px;font-size:14px;color:var(--muted)">{}</p>'.format(PRELIMINARY))
    content = content.replace('<main class="wrap">', '<main class="wrap">' + nav, 1)
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">'
            + ICONS + '<style>body{margin:0}</style></head><body>' + content + "</body></html>")


def main():
    if os.path.isdir(DOCS):
        shutil.rmtree(DOCS)
    os.makedirs(os.path.join(DOCS, "track"))
    open(os.path.join(DOCS, ".nojekyll"), "w").close()
    for icon in glob.glob("assets/*"):
        shutil.copy(icon, DOCS)
    for f in glob.glob("track/*.png") + glob.glob("track/*.pdf"):
        shutil.copy(f, os.path.join(DOCS, "track"))

    has_frontier = os.path.exists(capture_model.PRICES)
    if has_frontier:
        open(os.path.join(DOCS, "frontier.html"), "w", encoding="utf-8").write(frontier_page())

    open(os.path.join(DOCS, "methodology.html"), "w", encoding="utf-8").write(methodology_page(has_frontier))
    months = sorted(os.path.basename(p)[:-3] for p in glob.glob("track/????-??.md"))
    import track
    rec = track.load_record()
    for m in months:
        body = notice() + month_head(m) + render_month("track/{}.md".format(m)) + month_result(rec, m) + reproducibility(m)
        open(os.path.join(DOCS, m + ".html"), "w", encoding="utf-8").write(
            page("rankmean · " + month_name(m), body, m + ".html", has_frontier))

    if months:
        m = months[-1]
        share = ('<section class="card share"><h2>Share this list</h2><div class="share-row">'
                 '<a href="track/{0}.png"><img src="track/{0}.png" alt="Summary card for the {1} list" width="1080" height="1350" loading="lazy"></a>'
                 '<div><p>A ready-made image of this month\'s list, sized for Instagram and LinkedIn (1080 × 1350), '
                 'and the two-page report with the list, the efficient frontier, the data behind them, sources and references.</p>'
                 '<a class="btn" href="track/{0}.png" download="rankmean-{0}.png">Download the image</a>{2}</div></div></section>'
                 .format(m, month_name(m), ' <a class="btn ghost" href="track/{0}.pdf" download="rankmean-{0}.pdf">Download the report (PDF)</a>'.format(m)
                         if os.path.exists("track/{}.pdf".format(m)) else ""))
        body = notice() + month_head(m) + status_note() + render_month("track/{}.md".format(m)) + record_section(rec, months) + reproducibility(m) + share
    else:
        body = notice() + """<header class="head"><p class="eyebrow">rankmean · monthly list</p>
<h1>The first list will be published in January 2027</h1>
<p class="lede">Each month: the 10 stocks and ETFs that have behaved best against the global market (ACWX), the ones that capture more of its rises or less of its falls, depending on how the previous month closed.</p></header>
""" + status_note() + """
<div class="grid2">
<section class="card"><h2>How it works</h2>
<p>For every stock we measure its <em>up capture</em> (how much it rises when the market rises) and its <em>down capture</em> (how much it falls when the market falls), as expanding medians built from past data only. After a rising month the list is ranked by up capture; after a falling month, by down capture.</p>
<p>Each list is published once, with its date, and scored the following month against the global market and against the whole universe at equal weights. Returns include dividends and are before transaction costs.</p></section>
<section class="card"><h2>What you will find here</h2>
<p>The list of the month, last month's result, the full track record since the first list, and an interactive efficient frontier of the current names.</p>
{cta}</section>
</div>""".format(cta='<a class="cta" href="frontier.html">Explore the efficient frontier →</a>' if has_frontier else
                 "<p>The interactive efficient frontier goes live as soon as the full data set is loaded.</p>")
    backtests = backtest_entries(months)
    for e in backtests:
        open(os.path.join(DOCS, "backtest-{}.html".format(e["slug"])), "w", encoding="utf-8").write(backtest_page(e, has_frontier))
    body += archive_section(months, backtests)
    body += news_section()
    open(os.path.join(DOCS, "index.html"), "w", encoding="utf-8").write(page("rankmean", body, "index.html", has_frontier))
    print("site:", DOCS, "·", len(months), "publications ·", "with" if has_frontier else "without", "frontier")


if __name__ == "__main__":
    main()
