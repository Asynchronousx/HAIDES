"""H1 (task p9c2e1): the `haides` ground made calmer (the person, 9 December: «a gentler background color to the eye …
the dark monokai palette "calm" the white contrast because the background color it's more calm»), measured with the
app's own chain (`from_file` → `derive` → `apply_limits`).

Every `TEXT_ROLES` role reads at 4.5:1 or more on the ground AND on the derived `raised` (the selected row's ground)
as stated, with nothing moved by `apply_limits`; `accent` at 3:1 or more on both; `failed` is empty; `red` stays more
than CIE76 25 from `orange`; the ground's lightness L* is between 14 and 16 (Monokai's `#272822` is 15.8). The CIE76 and
L* figures are worked out apart (`tests.unit.model.test_palette.cie76`, the L* curve below), never by the module under
test.
"""
from ade.model import palette                                                # under test
from ade.model.palette import BUILTIN, TEXT_ROLES                            # the bundled palettes, the text roles
from tests.unit.model.test_palette import cie76                              # CIE76 worked out apart


def lightness(colour: str) -> float:
    """CIE L* of an sRGB colour, worked out apart: the luminance Y, then the L* curve."""
    lin = [(c / 255 / 12.92) if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4  # linear light
           for c in (int(colour[i:i + 2], 16) for i in (1, 3, 5))]           # the three channels
    y = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]                  # the luminance
    f = y ** (1 / 3) if y > (6 / 29) ** 3 else y / (3 * (6 / 29) ** 2) + 4 / 29  # the curve
    return 116 * f - 16                                                      # L*


def limited() -> palette.Palette:
    """`haides` as the app uses it: its file read, derived, the limits applied."""
    return palette.apply_limits(palette.from_file(BUILTIN["haides"]))       # the app's own chain


def test_the_haides_ground_is_as_light_as_monokais():
    """The ground's L* between 14 and 16 (BASE's #0b0e0f is 3.8)."""
    ground = limited().ground                                                # as used
    # Catches: the ink ground kept (L* 3.8), or a ground lifted past Monokai's lightness.
    assert 14 <= lightness(ground) <= 16, (ground, lightness(ground))


def test_every_text_role_reads_on_the_ground_and_on_raised():
    """Each text role 4.5:1 or more on the ground and on `raised`; `accent` 3:1 on both; nothing failed."""
    p = limited()                                                            # as used
    ground, raised = p.ground, p.roles["raised"]                             # the two grounds a word sits on
    low = {role: (round(palette.contrast(p.roles[role], ground), 2), round(palette.contrast(p.roles[role], raised), 2))
           for role in TEXT_ROLES}                                           # every figure, for the message
    # Catches: a role under 4.5:1 on the selected row (dim and red were at 4.20 and 4.10 with BASE's values over the
    # calmer ground), or one replaced by the text colour (`failed`).
    assert all(min(pair) >= 4.5 for pair in low.values()) and p.failed == (), (low, p.failed)
    accent = p.roles["accent"]                                               # the flame
    # Catches: the flame too dim to read as the lit square on either ground.
    assert min(palette.contrast(accent, ground), palette.contrast(accent, raised)) >= 3.0, accent


def test_the_red_stays_clear_of_the_orange():
    """`red` more than CIE76 25 from `orange` (orange is «needs you» and nothing else)."""
    p = limited()                                                            # as used
    # Catches: a red stated or lifted toward the orange until a failed state reads as «needs you».
    assert cie76(p.roles["red"], p.roles["orange"]) > 25, (p.roles["red"], p.roles["orange"])
