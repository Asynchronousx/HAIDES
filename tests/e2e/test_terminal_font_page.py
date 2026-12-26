"""The terminal's own font at a first start («the default font should be the one claude
code uses», answered «The terminal's own»), in headless Chrome on the fake app with the scene `terminal_font` (GNOME
Terminal's default profile: `Monospace 12`): the first state already holds `Monospace` at 16 px; the settings panel
lists that family first, chosen, under the Font head's note «the terminal's own first»; a family written `Monospace` is
drawn in the system's monospace (a run of text as wide as in `monospace`). A family that is set and not installed says
so under «Font», with the one drawn in its place; one that is there, and the system's own, say nothing. No session is
started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_terminal_font_page.py [--shots DIR]
"""
import json                                                                  # every value, printed
import subprocess                                                            # which font is here

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.settings_page import click                                    # a real press
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
WIDTH = """(f => { const s = document.createElement('span'); s.style.font = `16px ${f}`; s.style.whiteSpace = 'pre';
  s.textContent = 'made-up text drawn in one family, 0123456789'; document.body.append(s);
  const w = s.getBoundingClientRect().width; s.remove(); return w; })"""     # a run's width in a font list


def real() -> str:
    """A family that is on this computer, whichever: the one a browser would be given for «serif»."""
    said = subprocess.run(["fc-match", "-f", "%{family}", "serif"], capture_output=True, text=True, check=True).stdout
    return said.split(",")[0]                                                # its first name


GONE = """(e => [e.textContent, e.getClientRects().length > 0])(document.querySelector('.settings-font-gone'))"""


async def checks(person, _app) -> dict:
    """The first state, the settings panel, the widths."""
    page, seen = person.page, {}                                             # the page; what was found
    seen["values"] = await page.eval("(v => [v.font, v.size])(window.__ade.state().settings.values)")
    seen["var"] = await page.eval("window.__ade.state().settings.vars['--font']")
    await unfolded(person)                                                   # the manager
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'settings'})), 1)")
    await until(page, "document.querySelectorAll('.settings-fonts .settings-row').length > 1", 10.0)
    await settle(0.4)
    seen["fonts"] = await page.eval("[...document.querySelectorAll('.settings-fonts .settings-row')].map((r) => "
                                    "[r.textContent, r.classList.contains('chosen')])")
    seen["head"] = await page.eval("[...document.querySelectorAll('.panel-settings .settings-fold .settings-word')]"
                                   ".map((w) => w.textContent).find((w) => w === 'Font') + ' ' + "
                                   "document.querySelector('.settings-font-note').textContent")  # the row, its note
    await person.shot("terminal-font-settings")
    seen["widths"] = [await page.eval(f"{WIDTH}({json.dumps(seen['var'])})"), await page.eval(f"{WIDTH}('monospace')")]
    seen["gone"] = {}
    for family in ("Monospace", "Made-Up Nowhere Mono", real(), "Made-Up Nowhere Mono"):
        assert (await command(page, "font", {"family": family}))["ok"]; await settle(0.4)
        seen["gone"][family] = await page.eval(GONE)                         # its words; drawn or not
    await click(person, ".panel-settings .settings-fold", "Font"); await settle(0.3)  # open: the line over the list
    await person.shot("terminal-font-gone")
    await command(page, "zoom", {"percent": 140}); await settle(0.5); await person.shot("terminal-font-gone-140")
    return seen


def test_a_first_start_takes_the_terminals_own_font(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("terminal_font",), checks)           # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: Hack Nerd Font Mono 13 at a first start although the terminal names its own font.
    assert seen["values"] == ["Monospace", 16] and seen["var"] == '"Monospace", monospace'
    # Catches: the terminal's family not first, not chosen, or the head's note missing.
    assert seen["fonts"][0] == ["Monospace", True] and seen["head"] == "Font the terminal's own first"
    # Catches: `Monospace` drawn in another family than the system's monospace.
    assert abs(seen["widths"][0] - seen["widths"][1]) < 0.01
    # Catches: a font that is not there and nobody says so; one that is there, or the system's own, said to be missing.
    gone, quiet = seen["gone"].pop("Made-Up Nowhere Mono"), seen["gone"]
    assert gone == ["Made-Up Nowhere Mono is not installed: Made-Up Mono is drawn in its place", True]
    assert len(quiet) == 2 and all(one == ["", False] for one in quiet.values()), quiet
