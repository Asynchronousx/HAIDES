"""The two grips (the left bar's divider, the drawer's handle) are drawn alike on the
screen's own pixels: on a 150% screen at zoom 100, 110 and 125 each covers the same number of device rows, with the
same count of full rows; at 100% each is 3 full rows. Read from pictures of the page down each grip's middle column,
on the fake app with the scene `whole` at 1440×900, the guide's row attached, the bar shown, the key menu hidden and
the drawer open, corners square.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_grips_rows.py
"""
import asyncio                                                               # the browser and the app's process
import json                                                                  # values written into page scripts
import math                                                                  # rows rounded out

import pytest                                                                # the `browser` marker

from tests.e2e.pane_page import command                                      # a page's command
from tests.e2e.peek_page import attach_guide, move, window                   # the rig
from tests.e2e.shell_page import toggled                                     # the drawer
from tests.e2e.test_peek_focus import IN_FLOW                                # a region shown for real, in the grid
from tests.e2e.test_row_hover import PIXELS, rgb                             # a picture's pixels; a colour's channels
from tests.e2e.test_window import frames, until                              # two frames; a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GRIPS = """(() => { const out = {}, edge = (r) => [r.left, r.top, r.right, r.bottom];
  const g = document.querySelector('#bar > .bar-divider:not([hidden]) .grip');
  out.bar = edge(g.getBoundingClientRect());
  out.drawer = edge(document.querySelector('#handle-shell .shell-grip').getBoundingClientRect());
  return out; })()"""                                                        # each grip's box, CSS px
VARS = "(() => window.__ade.state().settings.vars)()"                        # the palette as pushed
CASES = ((1.5, 100), (1.5, 110), (1.5, 125), (1, 110))                       # the screen's scale and the zoom


def coverage(px: list, ground: tuple, dim: tuple) -> float:
    """How much of the grip a device pixel holds: 0 the ground, 1 the grip's colour, read on the channel that differs
    most between the two."""
    i = max(range(3), key=lambda c: abs(dim[c] - ground[c]))                 # the channel that tells them apart
    return (px[i] - ground[i]) / (dim[i] - ground[i])                        # the share of the grip's colour


def held(cov: list, mid: int) -> list:
    """The rows the grip holds: from its middle row up and down while each row holds some of it (a full row of the
    ground always parts it from the line or the edge above it)."""
    a = b = mid                                                              # the run's two ends
    while a > 0 and cov[a - 1] > 0.05:                                       # up, while the grip shows
        a -= 1                                                               # one more row
    while b < len(cov) - 1 and cov[b + 1] > 0.05:                            # down, likewise
        b += 1                                                               # one more row
    return cov[a:b + 1]                                                      # the grip's rows


async def rows(page, dpr: float, ground: tuple, dim: tuple) -> dict:
    """For each grip: (the device rows it covers, the full ones), read down its middle column in one picture."""
    boxes = await page.eval(GRIPS)                                           # where each grip is
    points, spans = [], {}                                                   # what to read; whose points are whose
    for name, (left, top, right, bottom) in boxes.items():                   # each grip
        x = (left + right) / 2                                               # its middle column
        y0, y1 = math.floor(top * dpr) - 3, math.ceil(bottom * dpr) + 3      # device rows around it
        mid = int((top + bottom) / 2 * dpr) - y0                             # its middle row, in its column
        spans[name] = (len(points), len(points) + y1 - y0, mid)              # its points' slice; the middle
        points += [[x, y / dpr] for y in range(y0, y1)]                      # one point per device row
    await frames(page)                                                       # drawn
    shot = await page.send("Page.captureScreenshot", {"format": "png"}, timeout=60)  # device pixels
    px = await page.eval(f"{PIXELS}({json.dumps(shot['data'])}, {json.dumps(points)})")
    out = {}                                                                 # per grip
    for name, (a, b, mid) in spans.items():                                  # each grip's column
        cov = held([coverage(p, ground, dim) for p in px[a:b]], mid)         # the rows it holds, how much of each
        out[name] = (len(cov), sum(c > 0.95 for c in cov))                   # rows covered, full rows
    return {"boxes": boxes, "rows": out}


async def body(tmp_path) -> dict:
    """Every case read once."""
    seen = {}                                                                # per case
    async with window(tmp_path) as person:                                   # scene `whole`
        page = person.page                                                   # page 1
        await attach_guide(page)                                             # the guide's row
        await command(page, "wing", {"wing": "bar", "shown": True}); await until(page, f"{IN_FLOW}('bar')")
        assert (await command(page, "setting", {"name": "quick_commands", "value": "asked"}))["ok"]  # nothing at the foot
        await toggled(person, True)                                          # the drawer open
        assert (await command(page, "corners", {"value": "square"}))["ok"]   # the person's
        for dpr, zoom in CASES:                                              # each case
            await page.send("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 900,
                                                                   "deviceScaleFactor": dpr, "mobile": False})
            assert (await command(page, "zoom", {"percent": zoom}))["ok"]    # the zoom
            await move(page, 900, 300); await asyncio.sleep(0.5)             # settled, the pointer away
            v = await page.eval(VARS)                                        # the palette
            seen[f"{dpr}-{zoom}"] = await rows(page, dpr, tuple(rgb(v["--ground"])), tuple(rgb(v["--dim"])))
    return seen                                                              # for the assertions


def test_the_two_grips_cover_the_same_device_rows_on_a_150_screen_and_3_rows_at_100(tmp_path):
    """Every value read once, then judged."""
    seen = asyncio.run(body(tmp_path))                                       # one run
    print(json.dumps(seen))                                                  # every value, before any is judged
    for case, got in seen.items():                                           # each case
        r = got["rows"]                                                      # each grip's rows
        if case.startswith("1-"):                                            # the 100% screen
            # Catches: a grip drawn thicker, thinner or blurred on a plain screen.
            assert set(r.values()) == {(3, 3)}, (case, got)
        else:                                                                # the 150% screen
            # Catches: a grip drawn half a device pixel off (6 rows, 3 full, against the other's 5 and 4): it then reads
            # thicker and softer than the other.
            assert r["bar"] == r["drawer"], (case, got)
