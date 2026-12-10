# -*- coding: utf-8 -*-
"""
Identidad visual de rankmean: la misma de la página interactiva de la frontera
(fondo blanco, Helvetica, azul / naranja / aqua para lista, mercado y universo).
La paleta pasó el validador de daltonismo; naranja y aqua quedan bajo 3:1 de
contraste, por eso siempre llevan etiqueta directa.
"""

# Mismo sistema visual que la página interactiva de la frontera (paleta validada de 3 series).
BG = "#ffffff"
IVORY = BG  # compatibilidad
INK = "#151a22"
INK2 = "#5b6372"
RULE = "#e2e6ee"
BRASS_RULE = RULE
STOCK = "#a7afbd"

NAVY = "#257de0"     # la lista publicada
OXBLOOD = "#f47230"  # el mercado global
BRASS = "#00b894"    # el universo / mínima varianza

SERIF = ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"]
DISPLAY = SERIF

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
