"""H1 (C1 and C2 of the look's second round): the two enlarge icons (a designer, 9 December: «re-think the enlarge session Icon; …
the correct one for enlarging would be the one that we have when opening a file»; «instead of the icon to enlarge the
file we need the rectangular box with the expansion to the left like expanding a column»), in headless Chrome on the
fake app with the scene `whole`. No session is started.

- The fold in the line draws `maximize-2` while it means «Session alone» and `minimize-2` while it means
  «Back» (a panel open over the session alone: the line is drawn and nothing is open to fold); the icon follows what
  a click does.
- The way back in the window's top bar, the session alone, draws `minimize-2`.
- The file control draws `panel-right-open` (its arrow points left) with the session shown, hint «Show the file
  alone», and `panel-right-close` (its arrow points right) with the file alone, hint «Bring the session back».
- The four drawings are four, each of cells; which way each arrow points: tests/unit/test_page_icons.py.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_enlarge_icons.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.look_a_page import guide_in_list                              # the manager, the guide attached
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ALONE = "document.getElementById('app').hasAttribute('data-alone')"           # the session alone
FACE = """((sel) => { const c = document.querySelector(sel); if (!c) return null; const s = c.querySelector('svg');
  return {name: s ? s.dataset.icon || null : null, hint: c.title, label: c.getAttribute('aria-label'),
    drawing: s ? [...s.querySelectorAll('.cells-rest path')].map((e) => e.getAttribute('d')).join() : null}; })"""  # a control's drawing: the outline of its cells

PAINTED = "!!document.querySelector('%s .cells-rest path')?.getAttribute('d')"


async def face(page, selector: str) -> dict:
    """The control's drawing, its hint and its name, as drawn now."""
    return await page.eval(f"{FACE}({selector!r})")                          # plain values


async def faces(person, _app) -> dict:
    """The fold meaning «Session alone», the file control both ways, the corner awake, the fold meaning «Back»."""
    page, seen = person.page, {}                                             # page 1; what was found
    await guide_in_list(person)                                              # the manager: the bar is shown
    seen["fold-alone"] = await face(page, "#controls .fold-ctl")             # something to fold away
    path = await until(page, "(d => d && d.first.length && d.first[0].path)(window.__ade.state().panels.diff)")
    await command(page, "open-file", {"path": path}); await until(page, "!document.getElementById('filepane').hidden")
    await until(page, PAINTED % "#filepane .file-alone")                     # a sign is painted once it has its size
    seen["file-shown"] = await face(page, "#filepane .file-alone")           # the session beside the file
    await command(page, "centre", {"shown": False})                          # the file alone
    await until(page, "window.__ade.state().view.centre === false"); await asyncio.sleep(0.4)
    seen["file-alone"] = await face(page, "#filepane .file-alone")           # the session hidden
    await person.shot("enlarge-file-alone")
    await command(page, "centre", {"shown": True}); await command(page, "close-file")
    await command(page, "fold"); await until(page, ALONE)                    # the session alone
    await asyncio.sleep(0.4)                                                 # drawn; at rest
    seen["alone"] = await face(page, "#topbar .tb-back")                     # the way back
    await person.shot("enlarge-alone")
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'help'})), 1)")  # a panel over it
    await until(page, f"!{ALONE}"); await asyncio.sleep(0.4)                 # the line drawn, nothing open
    seen["fold-back"] = await face(page, "#controls .fold-ctl")              # it brings back
    await person.shot("enlarge-fold-back")
    return seen                                                              # for the assertions


def test_the_enlarge_icons_follow_what_a_click_does(tmp_path, request):
    """H1: every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("whole",), faces)                    # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    want = {                                                                 # place → (drawing, hint)
        "fold-alone": ("maximize-2", "Session alone"), "fold-back": ("minimize-2", "Back"),
        "alone": ("minimize-2", "Back"), "file-shown": ("panel-right-open", "Show the file alone"),
        "file-alone": ("panel-right-close", "Bring the session back")}
    for place, (name, hint) in want.items():                                 # each control in its state
        got = seen[place]                                                    # as drawn
        # Catches: the old aggressive arrows (`maximize`, `minimize`, `expand`) still drawn, an icon that does not
        # follow the control's meaning, or a hint and a name that say another thing than the drawing.
        assert (got["name"], got["hint"], got["label"]) == (name, hint, hint), (place, got)
    # Catches: one drawing for two meanings, or two for one.
    drawn = {place: seen[place]["drawing"] for place in want}                # each control's cells
    assert all(drawn.values()) and drawn["fold-back"] == drawn["alone"], drawn
    assert len(set(drawn.values())) == 4, drawn
