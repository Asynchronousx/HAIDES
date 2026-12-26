"""Whole pixels at any zoom (at the settings in use: «long lists step by 21
and 22 px» at zoom 90). On the fake app with the scenes `whole` and `crowd` in headless Chrome, at zoom 90 with size 12
in a window of 1920×1080 (the settings in use) and at zoom 110 and 125 with size 13 in a window of 1440×900: every row
of the session list, of the Files tree and of New session's list of folders, every head, the tab row, the key
menu, every control box and every field of the panel has a height that is a whole number of pixels (within 0.01),
and consecutive rows of one list step by one same number; the top line, the Sessions head, the key menu and the rows
of a session list that is not scrolled stand on a whole pixel, and so does the tab row under a top line of a whole
height. Off the grid, measured: a session row 46.75 px high at 90 %, a tree line 21.59, a folder row 28.8.
What stays a half pixel by its nature is not asked: the bar's 3 : 2 shares of what is left, an even box centred in an
odd room, and a box one line of text high, whose line is rounded to the half pixel so that a line of 19.5 px stays
(the key menu's entries, 21.5 px at 110 %; the top line wrapped at 125 % on `whole`, a control's line, the gap and a
line of the layer's marks: 30 + 5 + 24.5). No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_whole_pixels.py [--shots DIR]
"""
import asyncio                                                               # pauses for the sheets
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker, the scenes

from tests.e2e.native_page import NOT_ABOVE                                  # a row not scrolled out above its list
from tests.e2e.new_session_page import press_line                            # a real press on a value
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
COMMAND = ("fetch('command', {{method: 'POST', headers: {{'Content-Type': 'application/json'}}, "
           "body: JSON.stringify({{name: {!r}, args: {}}})}}).then((r) => r.json())")  # what a click would send
CONDITIONS = ((1920, 1080, 12, 90), (1440, 900, 13, 110), (1440, 900, 13, 125))  # window, size, zoom
FRAMES = "new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r(1))))"  # laid out, drawn
BOXES = """((groups) => { const out = {};
  const seen = (e) => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  for (const [name, sel] of Object.entries(groups)) out[name] = [...document.querySelectorAll(sel)].filter(seen)
    .map((e) => { const r = e.getBoundingClientRect(); return [r.top, r.height]; });
  return out; })"""                                                           # [top, height] of each shown box
FIRST = (f"(rows => rows.length ? {NOT_ABOVE}(rows[0]) : null)([...document.querySelectorAll('#sessions .rows > .list-body"
         " > .row')])")                                                      # the session list not scrolled
WINDOW = {"sessions": "#sessions .row", "tree": "#files .tree-line", "heads": "#bar .section-head",
          "tabs": "#tabs", "menu": "#keymenu", "controls": "#app .ctl:not(#keymenu .ctl)",
          "head": "#sessions > .section-head"}                               # the window's boxes (the key menu's
                                                                             # entries are its words, one line each)
PANEL = {"folders": ".folder-names .folder-name", "fields": ".panel-new .new-line, .panel-new .other-box, "
         ".panel-new .folder-said, .panel-new .choice-fold", "acts": ".panel-new .ctl, .new-low .act"}  # the panel's
HEIGHTS = ("sessions", "tree", "heads", "tabs", "menu", "controls", "folders", "fields", "acts")  # whole heights
LISTS = ("sessions", "tree", "folders")                                      # lists whose rows step alike
TOPS = ("tabs", "head", "menu")                                              # boxes whose top is asked (the one
                                                                             # line over the session)


async def condition(person, w: int, h: int, size: int, zoom: int) -> dict:
    """The window at `w`×`h`, the size and the zoom set by their commands; the window's boxes, then the panel's."""
    page = person.page                                                       # the page
    await page.viewport(w, h)                                                # the window
    for name, args in (("size", f"{{px: {size}}}"), ("zoom", f"{{percent: {zoom}}}")):  # the two settings
        await page.eval(COMMAND.format(name, args))                          # as the panel sends them
    await until(page, f"(v => v.size === {size} && v.zoom === {zoom})(window.__ade.state().settings.values)")
    await asyncio.sleep(0.8)                                                 # the sheets apply, the widget refits
    await page.eval("document.getElementById('sessions').focus()")          # the key menu in full
    await page.eval(FRAMES)                                                  # drawn
    seen = await page.eval(f"{BOXES}({json.dumps(WINDOW)})")                 # the window's boxes
    seen["unscrolled"] = await page.eval(FIRST)                              # the session list's first row shown
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)")  # `+`
    await until(page, "!!document.querySelector('.panel-new .choice-fold')"); await press_line(person, "in")  # its list
    await until(page, "!!document.querySelector('.folder-names .folder-name')")  # filled
    await asyncio.sleep(0.4)                                                 # laid out
    await page.eval(FRAMES)                                                  # drawn
    seen.update(await page.eval(f"{BOXES}({json.dumps(PANEL)})"))            # the panel's boxes
    await person.key("Escape"); await person.key("Escape")                   # its list, then the panel
    await until(page, "document.getElementById('panel').hidden")
    return seen                                                              # for the assertions


def runner(row: str, click: bool):
    """The checks of one scene: the manager unfolded, `row` selected (clicked, or by the command an arrow sends, which
    wakes nothing), its tree drawn; then each condition."""
    async def checks(person, app) -> dict:
        page = person.page                                                   # the page
        await unfolded(person, row if click else None)                       # the wings, the focus in the list
        if not click:                                                        # selected as an arrow does
            await page.eval(COMMAND.format("select", f"{{session: {row!r}}}"))
            await until(page, f"window.__ade.state().view.selected === {row!r}")
        await until(page, "document.querySelectorAll('#files .tree-line').length > 0", 20)  # its tree drawn
        return {f"{w}x{h}-{size}-{zoom}": await condition(person, w, h, size, zoom) for w, h, size, zoom in CONDITIONS}
    return checks


def whole(value: float) -> bool:
    """A whole number of pixels, within 0.01."""
    return abs(value - round(value)) <= 0.01                                 # 22.0, not 21.6


@pytest.mark.parametrize("scene, row, click", [("whole", "0000000d", True), ("crowd", "000000c8", False)])
def test_every_row_head_control_and_field_is_a_whole_number_of_pixels(tmp_path, request, scene, row, click):
    """At 90 % (size 12, 1920×1080), 110 % and 125 % (size 13, 1440×900), on the scenes `whole` and `crowd`."""
    seen = run_pair(tmp_path, request, (scene,), runner(row, click))         # one run, three conditions
    print(f"seen: {json.dumps(seen)}")                                       # the evidence, in the log
    for key, boxes in seen.items():                                          # each condition
        # Catches (row 12): a box of a fractional height (21.6 at 90 %), which puts long lists on alternating pixels.
        for name in HEIGHTS:                                                 # each group of boxes
            bad = [round(b[1], 3) for b in boxes[name] if not whole(b[1])]   # heights off the pixel grid
            assert boxes[name] and not bad, (key, name, bad[:4], len(boxes[name]))
        # Catches: rows of one list that step by 21 then 22 px (each row placed on a fractional top).
        for name in LISTS:                                                   # each list
            steps = {round(b[0] - a[0], 2) for a, b in zip(boxes[name], boxes[name][1:])}  # top to top
            assert len(steps) <= 1 and all(whole(s) for s in steps), (key, name, sorted(steps))
        # Catches: the window's frame on a fractional top (the text then sits 1 px nearer one edge of a box).
        for name in TOPS:                                                    # each box asked
            assert all(whole(b[0]) for b in boxes[name]), (key, name, boxes[name])
        if boxes["unscrolled"]:                                              # rows from the first: their tops too
            assert all(whole(b[0]) for b in boxes["sessions"]), (key, "session tops", boxes["sessions"][:4])
