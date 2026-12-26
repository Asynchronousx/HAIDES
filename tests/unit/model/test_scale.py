"""The page's measures in whole pixels: every measure of `model/scale` at
100 % is its written value, and at any other zoom the value times the zoom rounded half up, once, so that a row, a box
and a gap are a whole number of pixels; the line is the text's size times the zoom times 1.5, rounded half up to the
half pixel, so that a line of 19.5 px at 100 % stays and a row of two lines is whole. One factor: the zoom.
"""
from decimal import ROUND_HALF_UP, Decimal                                   # an oracle apart from the code

import pytest                                                                # cases

from ade.model import scale                                                  # the code under test
from ade.model.settings import Settings                                      # the setting it reads

WRITTEN = {                                                                  # each measure at 100 %, written out
    "--s2": 2, "--s4": 4, "--s6": 6, "--s8": 8, "--s10": 10, "--s12": 12, "--s14": 14, "--s16": 16, "--s18": 18,
    "--s20": 20, "--s24": 24, "--s28": 28, "--s32": 32, "--s40": 40,         # the spacing steps
    "--control": 24, "--head": 28, "--field": 32, "--tab": 40, "--gutter": 32,  # the boxes, the bar's gutter
    "--bar-min": 240, "--bar-max": 360,                                      # the bar's two bounds
    "--icon": 16, "--bar-sign": 12, "--hint": 20, "--dline": 19, "--card-sign": 25, "--strip": 34,
    "--strip-entry": 26,                                                     # a mark within a line; the strip, its entry
    "--strip-list": 320, "--column": 600, "--theme-name": 96, "--swatch": 12, "--value-box": 48, "--choice": 76,
    "--account-menu": 320,                                                   # the account's menu in the top bar
    "--help-name": 136, "--file-max": 460, "--file-min": 300,                # the other lengths of the sheets
    "--mark": 16, "--about-mark": 56, "--wordmark": 17,                      # the mark, its About box, the wordmark
    "--card-mark": 56, "--first-mark": 128, "--first-wordmark": 22, "--start-column": 416,  # the start card's
    "--mark-row": 24, "--topbar": 36, "--bar-wordmark": 14,                  # the top bar: its mark, height, name
}
ZOOMS = (90, 110, 125, 150, 50)                                              # the zooms the task names


def half_up(value: Decimal, unit: Decimal) -> Decimal:
    """`value` rounded half up to a multiple of `unit`: the oracle, in decimal arithmetic, apart from `scale`."""
    return (value / unit).quantize(Decimal(1), rounding=ROUND_HALF_UP) * unit  # 21.6 → 22; 6.75 by halves → 7


def test_every_measure_at_100_is_its_written_value():
    # Catches: a measure that moves at the drawn size (zoom 100, size 13), or one renamed, added or left out.
    assert dict(scale.MEASURES) == WRITTEN                                   # name for name, value for value
    drawn = scale.measure_vars(Settings())                                   # the defaults: 13 px, 100 %
    assert drawn == {**{name: f"{px}px" for name, px in WRITTEN.items()}, "--line-height": "19.5px"}


@pytest.mark.parametrize("zoom", ZOOMS)
def test_each_measure_is_whole_at_any_zoom(zoom):
    # Catches: a fractional measure (at 90 % a row of 21.6 px: long lists step by 21 and 22 px), a rounding other
    # than half up, a measure rounded twice, or one that vanishes (0 px) at the smallest zoom.
    drawn = scale.measure_vars(Settings(zoom=zoom))                          # every measure at that zoom
    for name, px in WRITTEN.items():                                         # each measure
        want = half_up(Decimal(px) * zoom / 100, Decimal(1))                 # the measure times the zoom, half up
        assert drawn[name] == f"{int(want)}px", (zoom, name, drawn[name], want)
        assert int(want) >= 1, (zoom, name)                                  # none is 0


def test_the_rounding_written_out():
    # Catches: a rounding to even (22.5 → 22) or a truncation (21.6 → 21): the task's own cases, written out.
    at = lambda zoom: scale.measure_vars(Settings(zoom=zoom))                # the measures at a zoom
    assert at(90)["--control"] == "22px" and at(90)["--s8"] == "7px" and at(90)["--head"] == "25px"  # 21.6, 7.2, 25.2
    assert at(125)["--s10"] == "13px" and at(125)["--s18"] == "23px"         # 12.5 and 22.5: half up
    assert at(50)["--s2"] == "1px" and at(150)["--s2"] == "3px"              # 1 and 3: never 0
    assert at(110)["--column"] == "660px" and at(90)["--bar-max"] == "324px"  # the long ones too


@pytest.mark.parametrize("size, zoom, line", [(13, 100, "19.5px"), (12, 90, "16px"), (13, 110, "21.5px"),
                                              (9, 50, "7px"), (13, 150, "29.5px"), (24, 200, "72px")])
def test_the_line_is_the_text_times_the_zoom_times_one_and_a_half_to_the_half_pixel(size, zoom, line):
    # Catches: a line rounded to the whole pixel (19.5 px at 100 % would move), a line that ignores the size (the
    # text overflows its line), or a fractional line under a row (16.2 × 2: a row off the pixel grid).
    assert scale.measure_vars(Settings(size=size, zoom=zoom))["--line-height"] == line


def test_the_size_changes_only_the_line():
    # Catches: a second factor (a box that follows the text's size), which the setting refuses («`size` stays,
    # for the text alone»).
    small, large = scale.measure_vars(Settings(size=9)), scale.measure_vars(Settings(size=24))  # two sizes
    assert {k: v for k, v in small.items() if k != "--line-height"} == {k: v for k, v in large.items() if k != "--line-height"}
    assert (small["--line-height"], large["--line-height"]) == ("13.5px", "36px")  # 9 × 1.5 and 24 × 1.5
