"""The «waiting» mark's violet (25 December): ONE colour a palette, in the hue of the palette's own `purple`, a colour that
holds: deep, for its dot is still, without a light, and calls nobody. Never a role of its own (`model.palette.ROLES` is
unchanged). On a dark ground it is as deep as the dot still reads there; on a light one a step deeper than the role. Pure:
the page only sets the value it is given (`model.palette.style_vars`, `--waiting`).
"""
from __future__ import annotations

from typing import Callable                                                  # whether a colour reads

from ade.model.oklch import fitted, oklch                                    # the colour space

CHROMA = 0.17                                                                # at least so much colour, where it fits
DEEPER = 0.06                                                                # the lightness given away on a light ground
VIOLET = 295.0                                                               # the hue where the palette's purple is a grey
_GREY = 0.02                                                                 # the chroma under which a hue says nothing
_STEP = 0.005                                                                # the lightness added a step


def waiting_colour(purple: str, dark: bool, reads: Callable[[str], bool]) -> str:
    """The «waiting» violet of a palette whose role `purple` is this `#rrggbb`: on a `dark` ground the deepest one that
    `reads`, on a light one `DEEPER` than the role."""
    light, chroma, hue = oklch(purple)
    hue, chroma = hue if chroma > _GREY else VIOLET, max(chroma, CHROMA)     # its own, with enough of it
    if not dark:
        return fitted((light - DEEPER, chroma, hue))
    for step in range(int(1 / _STEP)):                                       # from black up
        if reads(found := fitted((step * _STEP, chroma, hue))):
            return found
    return purple                                                            # nothing does: the role as it is
