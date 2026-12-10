# -*- coding: utf-8 -*-
"""
rankmean visual identity, shared with the interactive frontier page
(white background, Helvetica; blue / orange / aqua for list, market and universe).
The palette passes the color-vision-deficiency validator; orange and aqua sit below
3:1 contrast, so they always carry a direct label.
"""

# Same visual system as the interactive frontier page (validated 3-series palette).
BG = "#ffffff"
IVORY = BG  # kept for compatibility
INK = "#151a22"
INK2 = "#5b6372"
RULE = "#e2e6ee"
BRASS_RULE = RULE
STOCK = "#a7afbd"

NAVY = "#257de0"     # the published list
OXBLOOD = "#f47230"  # the global market
BRASS = "#00b894"    # the universe / minimum variance

SERIF = ["Helvetica Neue", "Helvetica", "Arial", "Liberation Sans", "DejaVu Sans"]
DISPLAY = SERIF

MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]
MONTHS_SHORT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

DISCLAIMER = ("For educational purposes only. Not investment advice or an advisory service. "
              "Past performance does not guarantee future results.")


def available_fonts(stack=SERIF):
    """The fonts of the stack installed on this machine, in order. Passing only these to
    matplotlib avoids one "findfont: not found" warning per text element on Linux runners
    (Helvetica and Arial are macOS fonts; GitHub's runners use Liberation Sans)."""
    from matplotlib import font_manager
    installed = {f.name for f in font_manager.fontManager.ttflist}
    return [f for f in stack if f in installed] or ["DejaVu Sans"]


def setup(plt):
    plt.rcParams["font.family"] = available_fonts()
    plt.rcParams["axes.unicode_minus"] = True


def month(p):
    return "{} {}".format(MONTHS[p.month - 1], p.year)
