"""The «waiting» mark's violet (`model.waiting_colour`) among the page's variables (`--waiting`): in each built-in palette
and in imported ones it reads as a dot wherever its row stands, and no other state's dot could be taken for it. The
contrast and the distance are counted here by their own formulas (WCAG 2.2, CIE76), not by the code under test.
"""
import pytest                                                                # cases

from ade.model import palette                                                # the palettes, the variables
from ade.model.settings import Settings                                      # the defaults
from ade.model.waiting_colour import waiting_colour                          # the rule

MEASURED = {"haides": "#8d66d9", "haides-light": "#5b36a6", "dark": "#9468dc", "light": "#7b1795"}  # as decided
ANSI = ["#21222c", "#ff5555", "#50fa7b", "#f1fa8c", "#6272ff", "#ff79c6", "#8be9fd", "#f8f8f2",
        "#6272a4", "#ff6e6e", "#69ff94", "#ffffa5", "#d6acff", "#ff92df", "#a4ffff", "#ffffff"]
GREY = [*ANSI[:5], "#9a9a9a", *ANSI[6:13], "#9a9a9a", *ANSI[14:]]            # a palette whose magenta is a grey


def imported(ground: str, text: str, ansi: list) -> palette.Palette:
    """A palette of a person's own, as the app takes one."""
    return palette.apply_limits(palette.derive(palette.Palette(
        **{**vars(palette.from_file(palette.BUILTIN["dark"])), "ground": ground, "text": text, "cursor": text,
           "ansi": tuple(ansi), "roles": {}, "failed": ()})))


ALL = {**{name: palette.from_file(palette.BUILTIN[name]) for name in MEASURED},
       "imported, dark": imported("#282a36", "#f8f8f2", ANSI), "imported, grey": imported("#101418", "#e8e8e8", GREY)}


def rgb(colour: str) -> tuple:
    """`#rrggbb` as three numbers, 0 to 1."""
    return tuple(int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5))


def linear(colour: str) -> tuple:
    """In linear light."""
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb(colour))


def contrast(a: str, b: str) -> float:
    """WCAG's, of two colours."""
    one, two = sorted((sum(w * c for w, c in zip((0.2126, 0.7152, 0.0722), linear(x))) for x in (a, b)), reverse=True)
    return (one + 0.05) / (two + 0.05)


def mixed(a: str, b: str, share: float) -> str:
    """`share` of `b` in `a`, as `color-mix(in srgb, …)` does."""
    return "#" + "".join(f"{round(255 * (x + (y - x) * share)):02x}" for x, y in zip(rgb(a), rgb(b)))


def lab(colour: str) -> tuple:
    """CIE L*a*b*, D65."""
    r, g, b = linear(colour)
    curve = lambda t: t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116  # noqa: E731
    x, y, z = (curve(v) for v in ((0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047,
                                  0.2126729 * r + 0.7151522 * g + 0.0721750 * b,
                                  (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883))
    return 116 * y - 16, 500 * (x - y), 200 * (y - z)


def apart(a: str, b: str) -> float:
    """CIE76."""
    return sum((x - y) ** 2 for x, y in zip(lab(a), lab(b))) ** 0.5


@pytest.mark.parametrize("name", sorted(ALL))
def test_the_violet_reads_on_every_ground_and_is_no_other_states(name):
    # Catches: a dot that is lost on the selected row or under the pointer; one that is taken for the working, the ready,
    # the asking or the resting one.
    got = palette.style_vars(ALL[name], Settings())
    ground, raised, violet = got["--ground"], got["--raised"], got["--waiting"]
    reads = [contrast(violet, one) for one in (ground, raised, mixed(ground, got["--accent"], 0.08))]
    resting = mixed(ground, got["--dim"], int(got["--resting"][:-1]) / 100)  # as it is drawn
    far = {what: apart(violet, one) for what, one in
           (("working", got["--accent"]), ("ready", got["--ready"]), ("asks", got["--orange"]), ("rests", resting))}
    assert min(reads) >= 3.0 and min(far.values()) >= 25, (violet, reads, far)


@pytest.mark.parametrize("name", sorted(MEASURED))
def test_the_violet_of_each_palette_is_the_one_decided(name):
    # Catches: another hue, a paler one, or the palette's purple as it is.
    violet = palette.style_vars(ALL[name], Settings())["--waiting"]
    assert all(abs(x - y) <= 4 / 255 for x, y in zip(rgb(violet), rgb(MEASURED[name]))), violet


def test_on_a_dark_ground_it_is_as_deep_as_it_reads_and_where_nothing_reads_it_is_the_role():
    # Catches: a violet deeper than a dot may be; a colour made up where no depth is enough.
    asked = []
    found = waiting_colour("#c792ea", True, lambda colour: asked.append(colour) or contrast(colour, "#000000") >= 3)
    assert found == asked[-1] and contrast(found, "#000000") >= 3 > contrast(asked[-2], "#000000")
    assert waiting_colour("#c792ea", True, lambda colour: False) == "#c792ea"
