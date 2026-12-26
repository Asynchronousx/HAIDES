"""The window's top bar, in headless Chrome on the fake app with the scene `whole` and a stand-in host window with every
call (`topbar_page`). In the manager, folded, the session alone and the file alone, at 1920×1154, 1440×900 and
680×800: the bar stands at 0, 0, the window's width and 36 px; the mark's drawing is 24×24 and its ink (an eighth
into its box) is at the same x in all twelve, on the left edge of the word SESSIONS in the manager (within 1 px); the
name is shown from 900 px up and not under; every control's icon in the bar and in the pane's line is 16×16 (the
mark apart); every control and the mark are inside the window and topmost at their middle; the terminal's top is at
or under the bar's bottom. At a zoom of 125 % the bar is the measure at that zoom (45 px) and the ink rule holds. No
session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_topbar.py [--shots DIR]
"""
import asyncio                                                               # the run
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.lead_page import allows                                       # the sign that Settings allows
from tests.e2e.pane_page import command                                      # a command from the page
from tests.e2e.peek_page import attach_guide, window                         # the guide attached; the app and page
from tests.e2e.sign_sizes import BAR, WIDE                                   # how large a sign is, by its place
from tests.e2e.test_window import until                                      # a page condition
from tests.e2e.topbar_page import alone, file_only, folded, leave, manager, settled, with_host  # the four layouts

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SIZES = ((1920, 1154), (1440, 900), (680, 800))                              # the window's three sizes
LAYOUTS = {"manager": manager, "folded": folded, "alone": alone, "file": file_only}  # how each is reached
ZOOMED = "getComputedStyle(document.documentElement).getPropertyValue('--topbar').trim()"  # the pushed measure


def ink(seen: dict) -> float:
    """The mark's ink's left edge: its box's left plus an eighth of its width (the drawing starts 3 units in 24)."""
    return seen["mark"][0] + seen["mark"][2] / 8                             # in window pixels


async def checks(person) -> dict:
    """Every layout at every size; the manager at 125 %."""
    page, seen = person.page, {}                                             # the page; what was found
    await with_host(page, "all")                                             # every call of the host window
    await page.viewport(1440, 900)                                           # the drawn window's size
    await allows(page)                                                       # its sign is one of the bar's
    await attach_guide(page)                                                 # the guide's terminal
    for width, height in SIZES:                                              # each size
        await page.viewport(width, height)                                   # the window
        for name, reach in LAYOUTS.items():                                  # each layout
            seen[f"{name}@{width}"] = await reach(page)                      # drawn, read
            await person.shot(f"topbar-{name}-{width}")
            await leave(person)                                              # no panel, no file
    await page.viewport(1440, 900)                                           # back
    await command(page, "zoom", {"percent": 125})                            # larger
    await until(page, f"{ZOOMED} === '45px'")                                # the measures pushed at 125 %
    seen["zoom"] = await manager(page)                                       # the manager at 125 %
    await person.shot("topbar-zoom-125")
    await command(page, "zoom", {"percent": 100})                            # back
    await settled(page, "b.bar[3] === 36")                                   # drawn at 100 %
    return seen                                                              # for the assertions


def test_the_bar_stands_at_the_top_with_the_mark_at_one_place(tmp_path):
    """One run, every value read, then judged."""
    async def body():
        async with window(tmp_path) as person:                               # every wing hidden as it starts
            return await checks(person)
    seen = asyncio.run(body())                                               # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    word = seen["manager@1440"]["sessions"][0]                               # SESSIONS' left edge in the manager
    assert seen["manager@1920"]["sessions"][0] == word                       # the same at 1920
    for width, height in SIZES:                                              # each size
        for name in LAYOUTS:                                                 # each layout
            b = seen[f"{name}@{width}"]                                      # its reading
            # Catches: a bar that floats, is inset by the app's margin, or is not the measure's height.
            assert b["bar"] == [0, 0, width, 36], (name, width, b["bar"])
            # Catches: a mark that moves with the layout or the width, or stands off the list's word.
            assert b["mark"][2:] == [24, 24] and abs(ink(b) - word) <= 1, (name, width, b["mark"], word)
            # Catches: the name drawn in a narrow window, or missing in a wide one.
            assert (b["name"] is not None) == (width >= 900), (name, width, b["name"])
            # Catches: a control larger than the sessions' own icons, outside the window, or covered.
            for c in b["controls"] + b["line"]:                              # the bar's group and the pane's line
                wide = WIDE if "lead-ctl" in c["cls"] else BAR               # the leading session's sign: wider than high
                assert c["icon"][2:] == [wide, BAR] and c["inside"] and c["top"], (name, width, c)
            assert b["mark_ctl"]["inside"] and b["mark_ctl"]["top"], (name, width, b["mark_ctl"])
            # Catches: a terminal (or the file) drawn under the bar.
            for region in ("term", "file", "pane", "bar_list"):              # whatever is shown
                if b[region]:                                                # drawn
                    assert b[region][1] >= 36, (name, width, region, b[region])
    inks = {round(ink(seen[f"{n}@{w}"]), 3) for w, _h in SIZES for n in LAYOUTS}  # the twelve
    assert len(inks) == 1, inks                                              # one place
    assert [c["label"] for c in seen["manager@1440"]["line"]] == [
        "Let this session lead the others", "Help: what each part does", "Session alone"]
    zoom = seen["zoom"]                                                      # at 125 %
    # Catches: a bar that keeps 36 px when the window zooms, or a mark off the word at another zoom.
    assert zoom["bar"][3] == 45 and abs(ink(zoom) - zoom["sessions"][0]) <= 1, (zoom["bar"], zoom["mark"], zoom["sessions"])
