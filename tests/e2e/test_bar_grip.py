"""The left bar's grip stands free of its divider's line, as the drawer's grip stands on the ground: in the line's
row the line stops 4 px before the grip and starts again 4 px after it, the gap the ground's colour at rest and lit
alike, and the grip covers its 3 rows; beside a folded section (no grip) the line is whole. Read from pictures of the
page, on the fake app with the scene `whole` at 1440×900, the guide's row attached and the bar shown, at zoom 100 and
110 (corners square; and round at 110).

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_bar_grip.py
"""
import asyncio                                                               # the browser and the app's process
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.pane_page import command                                      # a page's command
from tests.e2e.peek_page import attach_guide, move, window                   # the rig
from tests.e2e.test_peek_focus import IN_FLOW                                # a region shown for real, in the grid
from tests.e2e.test_row_hover import PIXELS, near, rgb                       # a picture's pixels; colours compared
from tests.e2e.test_window import frames, until                              # two frames; a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
DIVIDER = """(() => { const d = document.querySelector('#bar > .bar-divider:not([hidden])');
  const g = d.querySelector('.grip'), r = d.getBoundingClientRect(), c = getComputedStyle(d, '::before');
  const b = g.getBoundingClientRect(), line = Math.round(r.top + parseFloat(c.top));
  return {left: r.left, right: r.right, line, fixed: d.classList.contains('fixed'),
    grip: [Math.round(b.left), Math.round(b.top), Math.round(b.right), Math.round(b.bottom)]}; })()"""  # the first one
VARS = "(() => window.__ade.state().settings.vars)()"                        # the palette as pushed
AWAY = (900, 300)                                                            # over the centre, off the bar
CASES = ((100, "square"), (110, "square"), (110, "round"))                   # the zooms and corners read


async def picture(page, points: list) -> list:
    """The colours at `points` in one picture of the page, two frames after the last change."""
    await frames(page)                                                       # drawn
    shot = await page.send("Page.captureScreenshot", {"format": "png"}, timeout=60)  # the whole page
    return await page.eval(f"{PIXELS}({json.dumps(shot['data'])}, {json.dumps(points)})")


def spots(d: dict) -> dict:
    """The points read: the line's row at the 4 px each side of the grip and the pixel past them; the grip's middle
    column from 4 rows above its box to 4 below."""
    left, top, right, bottom = d["grip"]                                     # the grip's box, whole pixels
    mid = (left + right) // 2                                                # its middle column
    return {"gap": [[x, d["line"]] for x in (*range(left - 4, left), *range(right, right + 4))],
            "line": [[left - 5, d["line"]], [right + 4, d["line"]]],
            "column": [[mid, y] for y in range(top - 4, bottom + 4)]}


async def read(page) -> dict:
    """The first divider as drawn now: its place, and the colours at its points."""
    d = await page.eval(DIVIDER)                                             # where it is
    at = spots(d)                                                            # what to read
    px = await picture(page, at["gap"] + at["line"] + at["column"])          # one picture
    return {"divider": d, "gap": px[:8], "line": px[8:10], "column": px[10:]}


async def body(tmp_path) -> dict:
    """Every case at rest and lit; then a fold of Files."""
    seen = {}                                                                # per case
    async with window(tmp_path) as person:                                   # scene `whole`
        page = person.page                                                   # page 1
        await attach_guide(page)                                             # the guide's row
        await command(page, "wing", {"wing": "bar", "shown": True}); await until(page, f"{IN_FLOW}('bar')")
        for zoom, corners in CASES:                                          # each case
            assert (await command(page, "zoom", {"percent": zoom}))["ok"]
            assert (await command(page, "corners", {"value": corners}))["ok"]
            await move(page, *AWAY); await asyncio.sleep(0.6)                # settled, the pointer away
            case = {"vars": await page.eval(VARS), "rest": await read(page)}  # at rest
            d = case["rest"]["divider"]                                      # the divider
            await move(page, d["left"] + 40, d["line"]); await asyncio.sleep(0.4)  # on it, off its grip
            case["lit"] = await read(page)                                   # lit
            seen[f"{zoom}-{corners}"] = case                                 # kept
        await move(page, *AWAY)                                              # away
        await page.eval("(document.querySelector('#files .label-files').click(), 1)")  # Files folded
        await until(page, "document.querySelector('#bar > .bar-divider:not([hidden])').classList.contains('fixed')")
        await asyncio.sleep(0.4)                                             # drawn
        d = await page.eval(DIVIDER)                                         # the divider over Files
        mid = int((d["left"] + d["right"]) / 2)                              # its middle
        seen["folded"] = {"divider": d, "row": await picture(page, [[x, d["line"]] for x in range(mid - 20, mid + 20)])}
    return seen                                                              # for the assertions


def test_the_bar_grip_stands_free_of_its_line_at_rest_and_lit_and_the_line_is_whole_beside_a_fold(tmp_path):
    """Every value read once, then judged."""
    seen = asyncio.run(body(tmp_path))                                       # one run
    print(json.dumps(seen))                                                  # every value, before any is judged
    for name, case in seen.items():                                          # each case
        if name == "folded":                                                 # judged below
            continue
        v = case["vars"]                                                     # the palette as pushed
        for state, line, grip in (("rest", v["--line"], v["--dim"]), ("lit", v["--accent"], v["--accent"])):
            got = case[state]                                                # as drawn
            # Catches: a grip on its line (the line running on through it), a gap that takes the lit colour, or a
            # gap of another width.
            assert all(near(px, rgb(v["--ground"])) for px in got["gap"]), (name, state, got["gap"])
            assert all(near(px, rgb(line)) for px in got["line"]), (name, state, got["line"])
            # Catches: a grip thinner or thicker than its 3 rows.
            assert sum(near(px, rgb(grip)) for px in got["column"]) == 3, (name, state, got["column"])
    folded, v = seen["folded"], seen["110-round"]["vars"]                    # the fold; the palette
    # Catches: a gap left in the line of a divider that has no grip.
    assert folded["divider"]["fixed"] and all(near(px, rgb(v["--line"])) for px in folded["row"]), folded
