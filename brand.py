# -*- coding: utf-8 -*-
"""
Identidad visual de rankmean (estilo clásico, "old money"): marfil, tinta verde
casi negra, filetes de latón; azul marino, vino y latón para las tres series.
La paleta de series pasó el validador de daltonismo (contraste del latón < 3:1:
por eso siempre lleva etiqueta directa).
"""

IVORY = "#f7f3ea"
INK = "#1c2420"
INK2 = "#5e5a50"
RULE = "#d9d0bd"
BRASS_RULE = "#b3882a"
STOCK = "#a8a08d"

NAVY = "#2b5c96"     # la lista publicada
OXBLOOD = "#a8433b"  # el mercado global
BRASS = "#b3882a"    # el universo / mínima varianza

SERIF = ["Baskerville", "Hoefler Text", "Big Caslon", "Georgia", "DejaVu Serif"]
DISPLAY = ["Didot", "Bodoni 72", "Baskerville", "Georgia", "DejaVu Serif"]

MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]
MONTHS_SHORT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

DISCLAIMER = ("For educational purposes only. Not investment advice or an advisory service. "
              "Past performance does not guarantee future results.")


def setup(plt):
    plt.rcParams["font.family"] = SERIF
    plt.rcParams["axes.unicode_minus"] = True


def month(p):
    return "{} {}".format(MONTHS[p.month - 1], p.year)
