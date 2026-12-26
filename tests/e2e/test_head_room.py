"""What gives way in the Sessions head for room, in headless Chrome at 1440×900 on the fake app (scene `head_need`): the
bar at 240, 280, 320 and 360 units and the zoom at 100 and 140 %, with two who need the person and with nobody. The table
is printed: the controls drawn, the width of their boxes, the count, the number of those who need you.

1. The same controls, in boxes of the same width, with nobody and with two: none comes or goes with the number.
2. The boxes narrow before the pencil and the history go, together, behind three dots; never under 24 pixels of the screen, nor
   narrower than a control's own box where all fits. `+`, the lens, the robot and the arrow always stand.
3. At 240 units and 140 % every control stands.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_head_room.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.head_need import WAITING                             # the scene's rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
HEAD = """(() => { const h = document.querySelector('#sessions .section-head'), r = h.getBoundingClientRect();
  const shown = [...h.querySelectorAll('.ctl')].filter((e) => e.getClientRects().length), seen = getComputedStyle(h);
  const drawn = (s) => { const e = h.querySelector(s); return e && e.getClientRects().length ? e.innerText.trim() : null; };
  return { bar: document.getElementById('bar').getBoundingClientRect().width, control: parseFloat(seen.getPropertyValue('--control')),
    names: shown.map((e) => e.classList[1]), widths: shown.map((e) => e.getBoundingClientRect().width), count: drawn(':scope > .dim'),
    need: drawn(':scope > .label-need:not(.need-room)'), tight: document.getElementById('bar').classList.contains('tight'),
    over: shown.at(-1).getBoundingClientRect().right - (r.right - parseFloat(seen.paddingRight)) }; })()"""  # as drawn
WIDTHS, ZOOMS = (240, 280, 320, 360), (100, 140)                             # the bar's units; the zoom, a percent
ALL = ["plus", "pencil", "history-ctl", "filter-ctl", "robot-ctl", "bar-keep"]  # left to right (the arrow's class: read)


async def table(page) -> dict:
    """The head at every width and zoom."""
    seen = {}
    for zoom in ZOOMS:
        assert (await command(page, "zoom", {"percent": zoom}))["ok"]; await settle(0.6)
        for width in WIDTHS:
            answer = await command(page, "widths", {"bar": width}); assert answer["ok"], answer
            await settle(0.6); seen[f"{width}@{zoom}"] = await page.eval(HEAD)
    return seen


async def checks(person, _app) -> dict:
    """Two who need the person, then nobody."""
    page, seen = person.page, {}
    await unfolded(person)
    for need, stopped in ((2, WAITING[:10]), (0, WAITING[10:])):
        for key in stopped:
            assert (await command(page, "stop", {"session": key}))["ok"]
        await until(page, f"window.__ade.state().need_you === {need}", 10.0); await settle(0.6)
        seen[str(need)] = await table(page); await person.shot(f"head-room-{need}")
    return seen


def test_the_boxes_narrow_first_and_no_control_goes_with_the_number(tmp_path, request):
    """The table printed before it is judged."""
    seen = run_pair(tmp_path, request, ("head_need",), checks)
    for need, rows in seen.items():
        for case, h in rows.items():
            print(f"| {need} | {case} | {h['bar']:g} | {' '.join(h['names'])} | {h['widths'][0]:g} of {h['control']:g} | "
                  f"{h['count']} | {h['need']} | {h['tight']} |")
    print(json.dumps(seen))
    for case, h in seen["2"].items():
        calm = seen["0"][case]
        assert (h["names"], h["widths"]) == (calm["names"], calm["widths"]), case  # Catches: one that goes with the number
        assert h["over"] <= 0.6 and calm["over"] <= 0.6, case                # Catches: the arrow past the head's end
        assert {"plus", "filter-ctl", "robot-ctl"} < set(h["names"]) and h["need"][0] == "2" and calm["need"] is None, case
        assert min(h["widths"]) >= min(24, h["control"]) - 0.01, case        # Catches: a box too small to press
        # Catches: a control gone while a box still had air to give.
        assert "dots-ctl" not in h["names"] or min(h["widths"]) < h["control"] or h["control"] <= 24, case
        # Catches: one of the two gone alone; dots beside what they stand for; dots that are not the last of the icons.
        assert h["names"][:-1] in (ALL[:-1], ["plus", "filter-ctl", "robot-ctl", "dots-ctl"]), case
    assert len(seen["2"]["240@140"]["names"]) == 5 and len(seen["2"]["360@100"]["names"]) == 6  # no room for all with air; the usual
    assert seen["2"]["360@140"]["widths"][0] == seen["2"]["360@140"]["control"]  # Catches: boxes narrowed with room to spare
