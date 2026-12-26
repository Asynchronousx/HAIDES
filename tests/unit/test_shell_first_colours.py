"""The window's first colours, before any file is kept, are the default palette's: the four defaults of
`shell/window_state.js` (`ground`, `accent`, `dim`, `text`) equal the ground, the accent, the dim and the text of the
palette a new settings file names, as the page draws them. The shell's file is read as text, never run.
"""
import re                                                                    # the defaults, found by their names
from pathlib import Path                                                     # the shell's tree

from ade.model.palette import BUILTIN, derive, from_file                     # the palettes, as the page gets them
from ade.model.settings import Settings                                      # the default palette's name

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
STATE = (REPO / "shell" / "window_state.js").read_text(encoding="utf-8")    # the shell's kept file's rules


def _default(name: str) -> str:
    """The value of `name` in the shell's `DEFAULTS`."""
    block = re.search(r"const DEFAULTS = Object\.freeze\(\{(.*?)\}\);", STATE, re.S)  # the defaults' object
    assert block, "DEFAULTS not found"                                       # it must be there
    match = re.search(rf"\b{name}: '(#[0-9a-f]{{6}})'", block.group(1))     # the colour
    assert match, f"{name} not found in DEFAULTS"                            # it must be there
    return match.group(1)                                                    # as written


def test_the_four_first_colours_are_the_default_palette_s():
    palette = derive(from_file(BUILTIN[Settings().palette]))                 # the default palette, as the page has it
    assert _default("ground") == palette.ground                              # the ground
    assert _default("accent") == palette.roles["accent"]                     # the mark's lit square
    assert _default("dim") == palette.roles["dim"]                           # its rest parts, the symbols
    assert _default("text") == palette.roles["text"]                         # the name under it
