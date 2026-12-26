"""The left bar's section heads in tracked capitals (the person: «distinctive at first sight»; GNOME's rule, a label or
an icon, never both), in headless Chrome on the fake app. No session is started.

L1. (`whole`) Sessions, Files: upper case, letter spacing 0.14 × the font's size (1.96 px at
    14 px, one pixel above the 13 px text), bold, in the text's colour; their words in the page stay `Sessions`, `Files`; no drawing in a
    label; «n need you» and the edit tag are not in capitals.
L2. At zoom 150 in a 1920×1080 window (at 1440×900 the bar stops at 461 px, where the Sessions label's tracking gives
    way first): the tracking follows the label's size, 2.94 px.
L3. (`head_need`, the bar at 240 px, twelve need you) the quiet label whole in capitals, the number whole.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_heads_caps.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.peek_page import attach_guide                                 # the guide attached
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_quiet_colours import ROLE                                # a role variable as the page draws it
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LABELS = """(() => [...document.querySelectorAll('.label-sessions, .label-files, .label-need, .label-edit')]
  .map((e) => { const c = getComputedStyle(e); return {cls: e.className.replace(' tight', ''), tight: e.classList.contains('tight'),
    text: e.textContent, transform: c.textTransform,
    spacing: c.letterSpacing, weight: c.fontWeight, colour: c.color, fill: c.backgroundColor, size: c.fontSize,
    svg: e.querySelectorAll('svg').length}; }))()"""                     # every head's label as drawn
HEAD = """(() => { const h = document.querySelector('#sessions .section-head'), l = h.querySelector('.label-sessions');
  const n = h.querySelector('.label-need');
  return {bar: Math.round(document.getElementById('bar').getBoundingClientRect().width), text: l.innerText,
    whole: l.scrollWidth <= l.clientWidth, number: n.innerText.trim(), numberWhole: n.scrollWidth <= n.clientWidth}; })()"""


async def two_zooms(person, _app) -> dict:
    """As it starts, then at zoom 150."""
    page, seen = person.page, {}                                             # the page; per look
    await page.viewport(1440, 900)                                           # the drawn window's size
    await attach_guide(page)                                                 # the guide: its Files
    await person.key("q", CTRL)                                              # the manager
    await until(page, "!document.getElementById('bar').hidden && "
                      "!document.getElementById('files').hidden", 10.0)      # the two heads drawn
    await settle(0.6)
    seen["roles"] = {n: await page.eval(f"{ROLE}({n!r})") for n in ("text", "ground", "purple", "blue")}
    seen["plain"] = await page.eval(LABELS)                                  # L1
    await person.shot("heads-caps-01")
    assert (await command(page, "widths", {"bar": 460}))["ok"]               # room for every part of the head
    await until(page, "Math.round(document.getElementById('bar').getBoundingClientRect().width) === 460", 5.0)
    await page.viewport(1920, 1080)                                          # room for the head at 150 %
    assert (await command(page, "zoom", {"percent": 150}))["ok"]             # one factor
    await until(page, "window.__ade.state().settings.values.zoom === 150"); await settle(0.8)
    seen["zoom"] = await page.eval(LABELS)                                   # L2
    return seen                                                              # for the assertions


def test_the_heads_are_in_tracked_capitals(tmp_path, request):
    """L1, L2: every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("whole",), two_zooms)              # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    roles = seen["roles"]                                                    # as drawn
    heads = {"label label-sessions": "Sessions", "label label-files": "Files"}
    quiet = {e["cls"]: e for e in seen["plain"]}                             # by class
    for cls, word in heads.items():                                          # L1
        e = quiet[cls]                                                       # as drawn
        # Catches: a head in the old words' case, another tracking, or the words in the page changed to capitals.
        assert (e["text"], e["transform"], e["spacing"], e["weight"], e["colour"], e["svg"], e["tight"]) == (
            word, "uppercase", "1.96px", "700", roles["text"], 0, False), cls  # 0.14em of the 14 px heading (one pixel above the text)
    # Catches: the capitals given to every label (the orange «n need you» and the edit tag are not heads).
    assert quiet["label label-need"]["transform"] == "none" and quiet["label label-edit"]["transform"] == "none"
    zoomed = {e["cls"]: e for e in seen["zoom"]}                             # L2
    # Catches: a tracking written in pixels (it would not follow the zoom).
    assert all(zoomed[cls]["spacing"] == "2.94px" and not zoomed[cls]["tight"] for cls in heads), seen["zoom"]  # 0.14em of 14 px at 150 %


async def narrow(person, _app) -> dict:
    """The bar at 240 px, twelve need you."""
    page = person.page                                                       # the page
    await unfolded(person)                                                   # the manager
    await until(page, "window.__ade.state().need_you === 12 && !!window.__ade.state().waited", 10.0)
    assert (await command(page, "widths", {"bar": 240}))["ok"]               # the narrowest the drag allows
    await until(page, "Math.round(document.getElementById('bar').getBoundingClientRect().width) === 240", 5.0)
    await settle(0.8)                                                        # the head fitted
    await person.shot("heads-caps-03-narrowest")
    return await page.eval(HEAD)                                             # as drawn


def test_the_capitals_never_cut_the_label_at_the_narrowest_bar(tmp_path, request):
    """L4: every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("head_need",), narrow)               # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: the tracking's extra width cutting «SESSIONS» (an ellipsis) where giving the tracking away would fit it.
    assert seen == {"bar": 240, "text": "SESSIONS", "whole": True, "number": "12", "numberWhole": True}
