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

import glob
import os
import re
import shutil

import markdown

import model1
from brand import DISCLAIMER, MONTHS

DOCS = "docs"
REPO = "https://github.com/LuisFalva/rankmean"
PRELIMINARY = os.environ.get("RANKMEAN_PRELIMINARY", "").strip()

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
.wrap { max-width: 1040px; margin: 0 auto; padding-block: 28px 56px; display: grid; gap: 28px;
  padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)); }
nav { display: flex; flex-wrap: wrap; gap: 6px 22px; align-items: baseline; padding-bottom: 16px; border-bottom: 1px solid var(--line); }
nav .brand { font: 700 13px var(--display); letter-spacing: .1em; text-transform: uppercase; color: var(--fg); text-decoration: none; margin-right: auto; }
nav a { color: var(--muted); text-decoration: none; font-size: 14px; }
nav a:hover, nav a[aria-current="page"] { color: var(--fg); }
a { color: var(--list); }
a:focus-visible, summary:focus-visible { outline: 2px solid var(--focus); outline-offset: 2px; }
.eyebrow { margin: 0; font-size: 12px; letter-spacing: .08em; text-transform: uppercase; color: var(--muted); font-weight: 600; }
h1 { margin: 0; font: 700 clamp(28px, 4.2vw, 44px)/1.08 var(--display); letter-spacing: -0.02em; text-wrap: balance; }
h2 { margin: 0; font: 700 19px/1.3 var(--display); letter-spacing: -0.01em; }
p { margin: 0; max-width: 68ch; }
.lede { color: var(--muted); font-size: 16px; }
.head { display: grid; gap: 10px; }
.card { background: var(--surface); border: 1px solid var(--line); border-radius: 12px; padding: 18px 20px; display: grid; gap: 12px; min-width: 0; }
.grid2 { display: grid; grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr); gap: 20px; align-items: start; }
.table-wrap { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; font-size: 14px; }
th, td { padding: 8px 10px; border-bottom: 1px solid var(--line); text-align: left; }
td { font-variant-numeric: tabular-nums; }
td:not(:first-child), th:not(:first-child) { white-space: nowrap; }
th { color: var(--muted); font-weight: 600; font-size: 12.5px; }
.body-md { display: grid; gap: 14px; }
.body-md h1 { display: none; }
.body-md h2 { margin-top: 10px; }
.body-md img { max-width: 100%; height: auto; border: 1px solid var(--line); border-radius: 12px; background: #fff; }
.share img { max-width: 100%; height: auto; border: 1px solid var(--line); border-radius: 12px; background: #fff; }
.archive { list-style: none; padding: 0; margin: 0; display: grid; gap: 6px; }
.notice { background: var(--surface); border: 1px solid var(--line); border-left: 3px solid var(--market); border-radius: 10px; padding: 12px 14px; font-size: 14px; color: var(--muted); }
.cta { display: inline-flex; align-items: center; gap: 8px; font-weight: 600; color: var(--fg); text-decoration: none; border: 1px solid var(--line); background: var(--surface); border-radius: 999px; padding: 8px 14px; width: fit-content; }
.cta:hover { border-color: var(--fg); }
footer { padding-top: 16px; border-top: 1px solid var(--line); font-size: 12.5px; color: var(--muted); display: grid; gap: 6px; }
@media (max-width: 820px) { .grid2 { grid-template-columns: minmax(0, 1fr); } }
"""

FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
         '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500'
         '&family=Inter:wght@400;500;600&family=Space+Grotesk:wght@500;700&display=swap">')


def month_name(slug):
    y, m = slug.split("-")
    return "{} {}".format(MONTHS[int(m) - 1], y)


def notice():
    return '<p class="notice">{}</p>'.format(PRELIMINARY) if PRELIMINARY else ""


def page(title, body, current, has_frontier):
    links = [("index.html", "This month's list")]
    if has_frontier:
        links.append(("frontier.html", "Efficient frontier"))
    links.append(("index.html#archive", "Archive"))
    nav = "".join('<a href="{}"{}>{}</a>'.format(h, ' aria-current="page"' if h == current else "", t) for h, t in links)
    return """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{title}</title>
<meta name="description" content="A monthly list of stocks and ETFs ranked by how they behave against the global market in rising and falling months, with a public track record.">
{fonts}<style>{style}</style></head>
<body><div class="wrap">
<nav><a class="brand" href="index.html">rankmean</a>{nav}<a href="{repo}">Source</a></nav>
{body}
<footer><p>{disc}</p><p>Every list is recorded with its date in <a href="{repo}/blob/master/track/picks.csv">track/picks.csv</a> and is never rewritten.</p></footer>
</div></body></html>
""".format(title=title, fonts=FONTS, style=STYLE, nav=nav, repo=REPO, body=body, disc=DISCLAIMER)


def render_month(path):
    text = open(path, encoding="utf-8").read()
    text = re.sub(r"\]\((?!https?://|track/)", "](track/", text)  # images live in docs/track/
    text = re.sub(r"^\*([^*].*)\*\s*$", "", text, flags=re.M)  # the disclaimer goes in every page footer
    html = markdown.markdown(text, extensions=["tables"])
    html = html.replace("<table>", '<div class="table-wrap"><table>').replace("</table>", "</table></div>")
    return '<div class="body-md">{}</div>'.format(html)


def month_head(slug):
    return ('<header class="head"><p class="eyebrow">rankmean · monthly list</p><h1>The {} list</h1></header>'
            .format(month_name(slug)))


def frontier_page():
    import frontier_viz
    tmp = os.path.join(DOCS, "_frontier.html")
    frontier_viz.build(tmp)
    content = open(tmp, encoding="utf-8").read()
    os.remove(tmp)
    nav = ('<nav style="display:flex;flex-wrap:wrap;gap:6px 22px;align-items:baseline;padding-bottom:16px;border-bottom:1px solid var(--line)">'
           '<a href="index.html" style="font:700 13px var(--display);letter-spacing:.1em;text-transform:uppercase;color:var(--fg);text-decoration:none;margin-right:auto">rankmean</a>'
           '<a href="index.html" style="color:var(--muted);text-decoration:none;font-size:14px">This month\'s list</a>'
           '<a href="frontier.html" aria-current="page" style="color:var(--fg);text-decoration:none;font-size:14px">Efficient frontier</a>'
           '<a href="index.html#archive" style="color:var(--muted);text-decoration:none;font-size:14px">Archive</a>'
           '<a href="{}" style="color:var(--muted);text-decoration:none;font-size:14px">Source</a></nav>'.format(REPO))
    if PRELIMINARY:
        nav += ('<p style="margin:0;background:var(--surface);border:1px solid var(--line);border-left:3px solid var(--market);'
                'border-radius:10px;padding:12px 14px;font-size:14px;color:var(--muted)">{}</p>'.format(PRELIMINARY))
    content = content.replace('<main class="wrap">', '<main class="wrap">' + nav, 1)
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">'
            '<style>body{margin:0}</style></head><body>' + content + "</body></html>")


def main():
    if os.path.isdir(DOCS):
        shutil.rmtree(DOCS)
    os.makedirs(os.path.join(DOCS, "track"))
    open(os.path.join(DOCS, ".nojekyll"), "w").close()
    for png in glob.glob("track/*.png"):
        shutil.copy(png, os.path.join(DOCS, "track"))

    has_frontier = os.path.exists(model1.PRICES)
    if has_frontier:
        open(os.path.join(DOCS, "frontier.html"), "w", encoding="utf-8").write(frontier_page())

    months = sorted(os.path.basename(p)[:-3] for p in glob.glob("track/????-??.md"))
    for m in months:
        body = notice() + month_head(m) + render_month("track/{}.md".format(m))
        open(os.path.join(DOCS, m + ".html"), "w", encoding="utf-8").write(
            page("rankmean · " + month_name(m), body, m + ".html", has_frontier))

    if months:
        m = months[-1]
        share = ('<section class="card share"><h2>Share this list</h2>'
                 '<img src="track/{0}.png" alt="Summary card for the {1} list" width="1080" height="1350" loading="lazy"></section>'
                 .format(m, month_name(m)))
        body = notice() + month_head(m) + render_month("track/{}.md".format(m)) + share
    else:
        body = notice() + """<header class="head"><p class="eyebrow">rankmean · monthly list</p>
<h1>The first list will be published in January 2027</h1>
<p class="lede">Each month: the 10 stocks and ETFs that have behaved best against the global market (ACWX), the ones that capture more of its rises or less of its falls, depending on how the previous month closed.</p></header>
<div class="grid2">
<section class="card"><h2>How it works</h2>
<p>For every stock we measure its <em>up capture</em> (how much it rises when the market rises) and its <em>down capture</em> (how much it falls when the market falls), as expanding medians built from past data only. After a rising month the list is ranked by up capture; after a falling month, by down capture.</p>
<p>Each list is published once, with its date, and scored the following month against the global market and against the whole universe at equal weights. Returns include dividends and are before transaction costs.</p></section>
<section class="card"><h2>What you will find here</h2>
<p>The list of the month, last month's result, the full track record since the first list, and an interactive efficient frontier of the current names.</p>
{cta}</section>
</div>""".format(cta='<a class="cta" href="frontier.html">Explore the efficient frontier →</a>' if has_frontier else
                 "<p>The interactive efficient frontier goes live as soon as the full data set is loaded.</p>")
    archive = "".join('<li><a href="{0}.html">{1}</a></li>'.format(m, month_name(m)) for m in reversed(months)) \
        or "<li>No lists published yet.</li>"
    body += '<section class="card" id="archive"><h2>Archive</h2><ul class="archive">{}</ul></section>'.format(archive)
    open(os.path.join(DOCS, "index.html"), "w", encoding="utf-8").write(page("rankmean", body, "index.html", has_frontier))
    print("site:", DOCS, "·", len(months), "publications ·", "with" if has_frontier else "without", "frontier")


if __name__ == "__main__":
    main()
