"""The three tones of a drawing (cells.css, `.cells-toned`: the ears `s`, the tone `#`, the muzzle `l`) read as the sheet
mixes them, in each built-in palette, for a sign that is grey and for one in the accent: every tone at least 3:1 on the
ground and on the raised ground of a selected line, and the three of them told apart. The sheet's own shares are read here.
"""
import re                                                                    # the sheet's shares
from pathlib import Path                                                     # the sheet

import pytest                                                                # one run a palette

from ade.model.palette import BUILTIN, apply_limits, contrast, derive, from_file  # the four, as pushed

SHEET = (Path(__file__).resolve().parents[2] / "ade/web/cells.css").read_text(encoding="utf-8")  # what the page uses
LEAST, APART = 3.0, 1.2                                                      # a sign that acts, on its ground; two tones
RULE = r"\.cells-toned > {} \{{ fill: light-dark\((.*)\); \}}"               # one tone's: on a light ground, on a dark one
PICK = {"s": r"\.cells-s", "#": r'\[class="cells-#"\]', "l": r"\.cells-l"}   # each tone's selector
SIDE = r"color-mix\(in srgb, currentColor (\d+)%, var\(--(\w+)\)\)|currentColor"  # a mix, or the text's colour itself


def mixed(sign: str, other: str, share: int) -> str:
    """`share` percent of the sign's colour, the rest the other's, as `color-mix(in srgb, …)` has it."""
    pairs = zip(*(bytes.fromhex(colour[1:]) for colour in (sign, other)))    # channel by channel
    return "#" + "".join(f"{round((a * share + b * (100 - share)) / 100):02x}" for a, b in pairs)


def tones(roles: dict, kind: str, sign: str) -> "dict[str, str]":
    """Each tone's colour for a sign of the colour `sign`."""
    out = {}
    for tone, selector in PICK.items():
        light, dark = re.finditer(SIDE, re.search(RULE.format(selector), SHEET).group(1))  # the two sides
        side = light if kind == "light" else dark                            # by the palette's kind
        out[tone] = mixed(sign, roles[side.group(2)], int(side.group(1))) if side.group(1) else sign
    return out


@pytest.mark.parametrize("name", sorted(BUILTIN))
def test_each_tone_reads_on_its_ground_and_beside_the_others(name):
    # Catches: ears that sink into the ground of a palette, a muzzle that a light ground swallows, two tones that are one.
    palette = apply_limits(derive(from_file(BUILTIN[name])))                 # as the page takes it
    for role in ("dim", "accent"):                                           # off; under the pointer and on
        three = tones(palette.roles, palette.kind, palette.roles[role])
        seen = {tone: min(contrast(colour, palette.roles[ground]) for ground in ("ground", "raised"))
                for tone, colour in three.items()}
        print(name, role, three, {tone: round(value, 2) for tone, value in seen.items()})
        assert min(seen.values()) >= LEAST, (role, seen)
        assert min(contrast(three["s"], three["#"]), contrast(three["#"], three["l"])) >= APART, (role, three)
