"""The page's measures (the look at the settings in use): every length the style sheets draw,
written at 100 %, and the same in whole pixels at the zoom. Pure.

One factor, the zoom («`size` stays, for the text alone»): a measure at a zoom is its value at
100 % times the zoom, rounded half up once, in whole-number arithmetic (10 px at 125 % is 13, 24 at 90 is 22), so that
a row, a box and a gap stand on whole pixels and a long list steps by one number. The text's own size is the setting
times the zoom, not rounded (the sheets multiply `--size` by `--zoom`); the line is that size times 1.5, rounded half up
to the half pixel, so that a line of 19.5 px stays at 13 px and 100 % and a row of two lines is whole everywhere.
The sheets keep each measure's value at 100 % as the default of `:root` (the page before its first state); the backend
sends the drawn ones with the palette's (`model.palette.style_vars`).
"""
from __future__ import annotations

from typing import Mapping                                                   # the table of measures

from ade.model.settings import Settings                                      # the size and the zoom

MEASURES: Mapping[str, int] = {                                              # name → px at 100 %
    # The spacing scale: every padding, margin and gap of the page is one of these.
    "--s2": 2, "--s4": 4, "--s6": 6, "--s8": 8, "--s10": 10, "--s12": 12, "--s14": 14, "--s16": 16, "--s18": 18,
    "--s20": 20, "--s24": 24, "--s28": 28, "--s32": 32, "--s40": 40,
    # The boxes of the vocabulary: a small control, a head line, a field row, a tab; the bar's gutter.
    "--control": 24, "--head": 28, "--field": 32, "--tab": 40, "--gutter": 32,
    # The bar's two bounds around its share of the window (32 %, a share: never a measure).
    "--bar-min": 240, "--bar-max": 360,
    # The other lengths the sheets draw, one name each.
    "--icon": 16,                                                            # a small control's icon
    "--bar-sign": 12,                                                        # a sign in a bar of the window: a head's
                                                                             # words are 13 px there (the labels 14), never smaller
    "--hint": 20,                                                            # the line of `… n more`
    "--dline": 19,                                                           # a line of a file or a diff
    "--card-sign": 25,                                                       # the sign over a card's words: one of the
                                                                             # sizes the family is drawn in
    "--strip": 34,                                                           # the subagent strip's height
    "--strip-entry": 26,                                                     # an entry of the strip
    "--strip-list": 320,                                                     # the strip's list, at least
    "--account-menu": 320,                                                   # the account's menu (its own box)
    "--column": 600,                                                         # a panel's column, at most
    "--theme-name": 96,                                                      # a palette's name column
    "--swatch": 12,                                                          # a palette's colour square
    "--value-box": 48,                                                       # the value between `−` and `+`
    "--choice": 76,                                                          # a choice of a settings row, at least
    "--help-name": 136,                                                      # the name column of the help panel
    "--file-max": 460, "--file-min": 300,                                    # the file pane's rule, around 40 %
    "--mark": 16,                                                            # the mark: its hand-tuned 16 px drawing
    "--about-mark": 56,                                                      # the mark's box in the About panel
    "--wordmark": 17,                                                        # the wordmark's height: capitals of 14 px
    "--card-mark": 56,                                                       # the empty pane's mark box
    "--first-mark": 128,                                                     # the first start's mark box
    "--first-wordmark": 22,                                                  # the first start's wordmark: capitals of 18 px
    "--start-column": 416,                                                   # the start card's actions: their column
    "--mark-row": 24,                                                        # the mark in the top bar: its 24 px drawing
    "--topbar": 36,                                                          # the window's top bar: its height
    "--bar-wordmark": 14,                                                    # the top bar's name: its height
}
_LINE = "--line-height"                                                      # the line's own variable
_HALVES_PER_LINE = 3                                                         # the leading, 1.5, in half pixels per px


def _whole(px: int, zoom: int) -> int:
    """`px` at `zoom` percent, rounded half up in whole numbers: 24 at 90 → 22 (21.6), 18 at 125 → 23 (22.5)."""
    return (px * zoom + 50) // 100                                           # half up, once, no float


def _line(size: int, zoom: int) -> str:
    """The line's height: `size` × `zoom` % × 1.5, rounded half up to the half pixel, as CSS (`19.5px`, `16px`)."""
    halves = (size * zoom * _HALVES_PER_LINE + 50) // 100                    # in half pixels, half up
    return f"{halves // 2}.5px" if halves % 2 else f"{halves // 2}px"        # 39 → 19.5px, 32 → 16px


def measure_vars(settings: Settings) -> dict[str, str]:
    """Every measure of `MEASURES` at `settings.zoom` in whole px (`--control`: `22px` at 90 %), and the line's height
    (`--line-height`: `19.5px` at 13 px and 100 %, `16px` at 12 px and 90 %). The page sets them as they are."""
    out = {name: f"{_whole(px, settings.zoom)}px" for name, px in MEASURES.items()}  # whole pixels
    out[_LINE] = _line(settings.size, settings.zoom)                         # to the half pixel
    return out                                                               # beside the palette's variables
