"""The window comes onto a screen of another scale while it is open (a laptop's own screen and a second one beside it,
or the system's setting changed): xterm draws its cells by the screen's pixels, so they are wider or narrower there
(7 px at 100 %, 7.5 at 200 %), and the box of the terminal stays as it is. The session's terminal and the drawer's
shell count their columns and rows again: the text ends within the box at every scale, and the program is told the grid.
In headless Chrome on the fake app, the scales by the protocol. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_new_screen.py [--shots DIR]
"""
import asyncio                                                               # the time a page has to follow
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.shell_page import attached, toggled                           # a session in front; the drawer open

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCALES = (2, 1.25, 1.5)                                                      # from 1; back to 1 the protocol tells no page
GRIDS = """(() => Object.fromEntries([['session', '#term'], ['shell', '#shell .shell-box']].map(([name, place]) => {
  const host = [...document.querySelectorAll(place)].find((e) => e.offsetHeight), pad = getComputedStyle(host);
  const drawn = host.querySelector('.xterm-screen').getBoundingClientRect(), px = (side) => parseFloat(pad[`padding${side}`]);
  return [name, { drawn: [drawn.width, drawn.height], room: [host.clientWidth - px('Left') - px('Right'),
    host.clientHeight - px('Top') - px('Bottom')] }]; })))()"""              # px: what xterm draws, and what it has


async def checks(person, _app) -> dict:
    """Both widgets on each screen in turn."""
    page, seen = person.page, []                                             # the page; what was found
    await attached(person, "00000001"); await toggled(person, True)          # both in sight
    for scale in (1, *SCALES):                                               # the first is the one it began on
        await page.send("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 900,
                                                               "deviceScaleFactor": scale, "mobile": False})
        await asyncio.sleep(0.6); await page.screenshot()                    # told, and a frame drawn
        await asyncio.sleep(0.4)                                             # the grid counted by then
        seen.append([scale, await page.eval("window.__ade.size()"), await page.eval(GRIDS)])
        await person.shot(f"screen-{len(seen)}-x{scale:g}")
    return {"seen": seen}


def test_both_terminals_fit_their_box_on_a_screen_of_another_scale(tmp_path, request):
    """1, 2, 1.25 and 1.5: never a column or a row beyond the box, never more than one of them free."""
    seen = run_pair(tmp_path, request, ("shell",), checks)["seen"]           # one run
    print(f"seen: {json.dumps(seen)}")                                       # before any is judged
    for scale, size, widgets in seen:
        for name, one in widgets.items():
            wide, high = (room - drawn for room, drawn in zip(one["room"], one["drawn"]))  # what is left free
            # Catches: the grid of the screen before: about 7 of 100 columns cut off at the right, the last row cut.
            assert wide >= 0 and high >= 0, (scale, name, size, one)
            # Catches: a window back on the coarser screen that keeps the few columns of the finer one.
            assert wide < 40 and high < 40, (scale, name, size, one)
