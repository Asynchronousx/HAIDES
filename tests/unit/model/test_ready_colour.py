"""The «ready» mark's green (`model.ready_colour`) and its one place among the page's variables (`--ready`): the
board's column 5 in each built-in palette, drawn from the palette's own green and accent, never either as it is."""
import pytest                                                                # cases

from ade.model import palette                                                # the built-in palettes, the variables
from ade.model.ready_colour import ready_colour                              # the rule
from ade.model.settings import Settings                                      # the defaults

BUILT = {"haides": "#4ba35f", "haides-light": "#015c2f", "dark": "#42c865", "light": "#02573b"}  # what the rule
# computes, pinned; X1's picked values are the same (column 5 of the board) but `light`'s, #035b3e: its green has moved a
# step since, to read on the selected row, and the ready green follows it by 4 a channel at most
PICKED = {"haides": (75, 163, 95), "haides-light": (1, 92, 47), "dark": (66, 200, 101), "light": (3, 91, 62)}


def rgb(colour: str) -> tuple[int, int, int]:
    """A `#rrggbb` as three numbers."""
    return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))               # red, green, blue


def roles(name: str) -> dict[str, str]:
    """A built-in palette's derived roles."""
    return palette.derive(palette.from_file(palette.BUILTIN[name])).roles    # every role


@pytest.mark.parametrize("name", sorted(BUILT))
def test_the_ready_green_of_each_palette_is_the_one_picked(name):
    """The rule on the palette's own green and accent gives the value picked, within 6 a channel, and `style_vars`
    carries exactly that value as `--ready`."""
    got = roles(name)                                                        # the palette as derived
    colour = ready_colour(got["green"], got["accent"])                       # the rule
    # Catches: another rule (a plain mix, the browser's clipping, another share or depth) or other inputs.
    assert colour == BUILT[name]
    assert all(abs(x - y) <= 6 for x, y in zip(rgb(colour), PICKED[name]))   # within 6 of the picked value
    # Catches: a value computed but never handed to the page, or one computed from other roles.
    assert palette.style_vars(palette.from_file(palette.BUILTIN[name]), Settings())["--ready"] == colour


@pytest.mark.parametrize("name", sorted(BUILT))
def test_the_ready_green_is_neither_the_accent_nor_orange_nor_the_palette_green(name):
    """At least 7 a channel away, somewhere, from each of the three."""
    got = roles(name)                                                        # the palette as derived
    colour = rgb(ready_colour(got["green"], got["accent"]))                  # the ready green
    for role in ("accent", "orange", "green"):                               # the three it must not be
        # Catches: a «ready» drawn in a colour the person already reads as another state.
        assert max(abs(x - y) for x, y in zip(colour, rgb(got[role]))) > 6, role


def test_two_greys_give_a_deeper_grey():
    """Two greys mix into a grey: no colour of the rule's own, only the lightness given away (0.10 in OKLCH)."""
    # Catches: a rule that adds a hue of its own (a fixed green) instead of drawing it from the two roles.
    assert ready_colour("#808080", "#808080") == "#636363"
