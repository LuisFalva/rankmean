# -*- coding: utf-8 -*-
"""
Sitio público en GitHub Pages (carpeta docs/).

    python build_site.py

- index.html: la lista más reciente de track/ (o un aviso si aún no hay) y el archivo.
- AAAA-MM.html: cada publicación mensual.
- frontera.html: la frontera eficiente interactiva (si ya están los precios).
Todo sale de track/ y de prices_av.csv; docs/ se regenera completo cada vez.
"""

import glob
import os
import re
import shutil

import markdown

DOCS = "docs"
REPO = "https://github.com/LuisFalva/rankmean"
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
DISCLAIMER = ("Contenido educativo. No es una recomendación de inversión ni un servicio de asesoría; "
              "rendimientos pasados no garantizan rendimientos futuros.")

STYLE = """
:root {
  --bg: #f7f8fb; --surface: #ffffff; --fg: #151a22; --muted: #5b6372; --line: #e2e6ee; --accent: #257de0;
  --display: "Space Grotesk", "Helvetica Neue", Arial, sans-serif;
  --body: "Inter", "Helvetica Neue", Arial, sans-serif;
  --mono: "IBM Plex Mono", ui-monospace, Menlo, monospace;
}
@media (prefers-color-scheme: dark) {
  :root { --bg: #0f1217; --surface: #161a21; --fg: #edf0f5; --muted: #a0a8b6; --line: #262c36; --accent: #338ced; color-scheme: dark; }
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--fg); font: 15px/1.6 var(--body); }
.wrap { max-width: 860px; margin: 0 auto; padding-block: 28px 56px;
  padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)); }
nav { display: flex; flex-wrap: wrap; gap: 6px 20px; align-items: baseline; padding-bottom: 18px; border-bottom: 1px solid var(--line); margin-bottom: 28px; }
nav .brand { font: 700 15px var(--display); letter-spacing: .06em; text-transform: uppercase; color: var(--fg); text-decoration: none; margin-right: auto; }
nav a { color: var(--muted); text-decoration: none; font-size: 14px; }
nav a:hover, nav a[aria-current="page"] { color: var(--fg); }
a { color: var(--accent); }
a:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
h1 { font: 700 clamp(28px, 5vw, 42px)/1.1 var(--display); letter-spacing: -0.02em; margin: 0 0 14px; text-wrap: balance; }
h2 { font: 700 21px/1.25 var(--display); margin: 36px 0 10px; }
p { max-width: 68ch; }
.lede { color: var(--muted); font-size: 16.5px; }
.table-wrap { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; font-size: 14px; }
th, td { padding: 8px 10px; border-bottom: 1px solid var(--line); text-align: left; }
td { font-variant-numeric: tabular-nums; }
th { color: var(--muted); font-weight: 600; font-size: 13px; }
img { max-width: 100%; height: auto; border: 1px solid var(--line); border-radius: 10px; background: #fff; }
.archive { list-style: none; padding: 0; display: grid; gap: 6px; }
.card { background: var(--surface); border: 1px solid var(--line); border-radius: 12px; padding: 18px 20px; }
footer { margin-top: 48px; padding-top: 16px; border-top: 1px solid var(--line); font-size: 12.5px; color: var(--muted); }
"""

FONTS = ('<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500'
         '&family=Inter:wght@400;500;600&family=Space+Grotesk:wght@500;700&display=swap">')


def mes(slug):
    y, m = slug.split("-")
    return "{} {}".format(MESES[int(m) - 1], y)


def page(title, body, current, has_frontier):
    links = [("index.html", "Lista del mes")]
    if has_frontier:
        links.append(("frontera.html", "Frontera eficiente"))
    links.append(("index.html#archivo", "Archivo"))
    nav = "".join('<a href="{}"{}>{}</a>'.format(h, ' aria-current="page"' if h == current else "", t) for h, t in links)
    return """<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{title}</title>
<meta name="description" content="Lista mensual de acciones y ETF ordenada por su comportamiento frente al mercado global en alzas y bajas, con historial público.">
{fonts}<style>{style}</style></head>
<body><div class="wrap">
<nav><a class="brand" href="index.html">rankmean</a>{nav}<a href="{repo}">Código</a></nav>
{body}
<footer><p>{disc}</p><p>El historial se registra en <a href="{repo}/blob/master/track/picks.csv">track/picks.csv</a>: cada lista queda con su fecha en git y nunca se reescribe.</p></footer>
</div></body></html>
""".format(title=title, fonts=FONTS, style=STYLE, nav=nav, repo=REPO, body=body, disc=DISCLAIMER)


def render_month(path):
    text = open(path, encoding="utf-8").read()
    text = text.replace("](", "](track/") if "](track/" not in text else text  # imágenes dentro de docs/track/
    text = re.sub(r"^\*([^*].*)\*\s*$", "", text, flags=re.M)  # el aviso va en el pie de cada página
    html = markdown.markdown(text, extensions=["tables"])
    return html.replace("<table>", '<div class="table-wrap"><table>').replace("</table>", "</table></div>")


def main():
    if os.path.isdir(DOCS):
        shutil.rmtree(DOCS)
    os.makedirs(os.path.join(DOCS, "track"))
    open(os.path.join(DOCS, ".nojekyll"), "w").close()
    for png in glob.glob("track/*.png"):
        shutil.copy(png, os.path.join(DOCS, "track"))

    has_frontier = os.path.exists("prices_av.csv")
    if has_frontier:
        import frontier_viz
        tmp = os.path.join(DOCS, "_frontera.html")
        frontier_viz.build(tmp)
        content = open(tmp, encoding="utf-8").read()
        os.remove(tmp)
        back = '<p style="margin:0 0 -8px"><a href="index.html" style="font-size:14px">← Lista del mes</a></p>'
        content = content.replace('<main class="wrap">', '<main class="wrap">' + back, 1)
        open(os.path.join(DOCS, "frontera.html"), "w", encoding="utf-8").write(
            '<!doctype html><html lang="es"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">'
            '<style>body{margin:0}</style></head><body>' + content + "</body></html>")

    months = sorted(os.path.basename(p)[:-3] for p in glob.glob("track/????-??.md"))
    for m in months:
        open(os.path.join(DOCS, m + ".html"), "w", encoding="utf-8").write(
            page("rankmean · " + mes(m), render_month("track/{}.md".format(m)), m + ".html", has_frontier))

    if months:
        latest = render_month("track/{}.md".format(months[-1]))
        img = '<p><img src="track/{}.png" alt="Resumen de la lista de {}" width="1080" height="1350" loading="lazy"></p>'.format(months[-1], mes(months[-1]))
        body = latest + "<h2>Para compartir</h2>" + img
    else:
        body = """<h1>La primera lista se publica en enero de 2027</h1>
<p class="lede">Cada mes, las 10 acciones y ETF que mejor se comportan frente al mercado global (ACWX): las que más acompañan las alzas o menos acompañan las bajas, según cómo cerró el mes anterior.</p>
<div class="card"><h2 style="margin-top:0">Cómo funciona</h2>
<p>Para cada acción se calcula su <em>up capture</em> (cuánto sube cuando el mercado sube) y su <em>down capture</em> (cuánto baja cuando el mercado baja), como medianas acumuladas con datos pasados. Si el mes anterior fue de alza, la lista se ordena por up capture; si fue de baja, por down capture.</p>
<p>Cada lista se publica una sola vez, con su fecha, y su resultado se mide el mes siguiente contra el mercado global y contra todo el universo con peso igual. Rendimientos con dividendos, sin costos de transacción.</p></div>"""
        if has_frontier:
            body += '<p>Mientras tanto, puedes explorar la <a href="frontera.html">frontera eficiente</a> de la lista vigente.</p>'
    archive = "".join('<li><a href="{0}.html">{1}</a></li>'.format(m, mes(m).capitalize()) for m in reversed(months)) \
        or "<li>Todavía no hay listas publicadas.</li>"
    body += '<h2 id="archivo">Archivo</h2><ul class="archive">{}</ul>'.format(archive)
    open(os.path.join(DOCS, "index.html"), "w", encoding="utf-8").write(page("rankmean", body, "index.html", has_frontier))
    print("sitio:", DOCS, "·", len(months), "publicaciones ·", "con" if has_frontier else "sin", "frontera")


if __name__ == "__main__":
    main()
