"""The «ready» mark's green (18 December): ONE colour a palette, drawn from the palette's own `green` and `accent`,
never a role of its own (`model.palette.ROLES` is unchanged) and never either of them as it is.

The rule picked on the board (column 5, «the emerald»): the palette's green at 75 % and its accent at 25 %, mixed in
OKLCH by the shorter arc of the hue (as CSS `color-mix(in oklch, …)` does), then 0.10 less lightness, then its chroma
lowered, a little at a time, until it fits sRGB. It is computed here, not in a sheet, because a browser fits an
out-of-gamut colour by clipping each channel, which moves the green of the light palettes away from the one picked
(measured on the shell's Chromium, 18 December). Pure: no I/O, the page only sets the value it is given
(`model.palette.style_vars`, `--ready`).
"""
from __future__ import annotations

from ade.model.oklch import fitted, oklch                                    # the colour space

GREEN_SHARE = 0.75                                                           # the palette's green in the mix
DEEPER = 0.10                                                                # the lightness given away


def ready_colour(green: str, accent: str) -> str:
    """The «ready» green of a palette whose `green` and `accent` roles are these `#rrggbb`: the board's rule."""
    g, a = oklch(green), oklch(accent)                                       # both in OKLCH
    turn = ((a[2] - g[2] + 180) % 360) - 180                                 # the shorter way between the hues
    rest = 1 - GREEN_SHARE                                                   # the accent's share
    mixed = (g[0] * GREEN_SHARE + a[0] * rest, g[1] * GREEN_SHARE + a[1] * rest, (g[2] + turn * rest) % 360)
    return fitted((mixed[0] - DEEPER, mixed[1], mixed[2]))                   # deeper, then fitted
