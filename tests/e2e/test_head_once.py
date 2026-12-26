"""The left bar dragged by its edge, wider and narrower, in headless Chrome at 1920×1152 on the fake app with the scene
`head_need` (fourteen rows, twelve need you). No session is started.

A real drag of the edge, six pixels at a time, from the narrowest bar to the widest and back, at zoom 100 and 140, with
twelve who need you and with nobody. At every width the head's parts that are drawn are read. Each part comes once on
the way to a wider bar, stays, and goes once on the way back, at the same width; the dots, which stand for two controls
that have no room, go once instead.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_head_once.py
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_head_roomy import need_down_to                           # rows that need nobody any more
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.head_need import WAITING                             # the rows that need you

pytestmark = pytest.mark.browser                                             # collected only with --e2e
STEP = 6                                                                     # pixels of a drag, each read
PARTS = {"count": ":scope > .dim", "need": ":scope > .label-need .need-n", "words": ":scope > .label-need .need-words",
         "wait": ":scope > .need-waited", "pencil": ".pencil", "history": ".history-ctl", "dots": ".dots-ctl"}
DRAWN = """new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(() => { const parts = %s,
  h = document.querySelector('#sessions .section-head'), bar = document.getElementById('bar');
  done([Math.round(bar.getBoundingClientRect().width), Object.keys(parts).filter((name) => {
    const el = h.querySelector(parts[name]); return !!el && el.getBoundingClientRect().width > 0; })]); })))
""" % json.dumps(PARTS)                                                      # two frames after a move: the width, the parts
EDGE = """(() => { const r = document.getElementById('handle-bar').getBoundingClientRect();
  return [r.x + r.width / 2, r.y + r.height / 2]; })()"""                    # where the edge is taken


async def dragged(page) -> list:
    """The edge taken at the narrowest bar, moved to the widest and back: [the width, the parts drawn] at each move."""
    x, y = await page.eval(EDGE)                                             # in its middle

    async def move(kind: str, at: float) -> None:
        await page.send("Input.dispatchMouseEvent", {"type": kind, "x": at, "y": y, "button": "left", "buttons": 1,
                                                     "clickCount": 1})       # held all the way
    await move("mousePressed", x)
    seen = [await page.eval(DRAWN)]                                          # the narrowest
    while len(seen) < 2 or seen[-1][0] != seen[-2][0]:                       # until it gets no wider
        x += STEP
        await move("mouseMoved", x)
        seen.append(await page.eval(DRAWN))
    turn = len(seen)                                                         # the widest, read twice
    while seen[-1][0] > seen[0][0]:                                          # and back
        x -= STEP
        await move("mouseMoved", x)
        seen.append(await page.eval(DRAWN))
    await move("mouseReleased", x)
    return [seen[:turn], seen[turn:]]


async def checks(person, _app) -> dict:
    """Twelve who need you, then nobody; each at two zooms."""
    page, seen = person.page, {}                                             # the page; per case
    await unfolded(person)                                                   # the manager
    await page.viewport(1920, 1152)                                          # room for a bar with every part at both zooms
    await until(page, "window.__ade.state().need_you === 12 && !!window.__ade.state().waited", 10.0)
    for need in (12, 0):
        if not need:
            await need_down_to(page, WAITING, 0)                             # all of them stopped
        for zoom in (100, 140):
            assert (await command(page, "zoom", {"percent": zoom}))["ok"]
            assert (await command(page, "widths", {"bar": 240}))["ok"]       # the narrowest, in the 100 % scale
            await until(page, f"({DRAWN}).then(([width]) => width === {240 * zoom // 100})")
            await settle(0.4)                                                # laid out
            seen[f"{need} at {zoom}"] = await dragged(page)
    return seen


def changes(way: list, part: str) -> list:
    """The widths at which `part` came or went, along one way of the drag."""
    drawn = [(width, part in parts) for width, parts in way]
    return [f"{'+' if now else '-'}{width}" for (_, was), (width, now) in zip(drawn, drawn[1:]) if was != now]


def test_each_part_of_the_head_comes_once_and_goes_once_while_the_bar_is_dragged(tmp_path, request):
    seen = run_pair(tmp_path, request, ("head_need",), checks)               # one run
    told = {case: {part: [changes(way, part) for way in ways] for part in PARTS} for case, ways in seen.items()}
    print(json.dumps(told, indent=1))                                        # every threshold, before any is judged
    for case, parts in told.items():
        need = case.startswith("12")                                         # somebody needs you
        for part, (wider, narrower) in parts.items():
            first, last = ("-", "+") if part == "dots" else ("+", "-")
            # Catches: a part that comes, goes and comes again while the bar only gets wider (the number of sessions).
            assert len(wider) <= 1 and len(narrower) <= 1, (case, part, wider, narrower)
            assert all(at[0] == first for at in wider) and all(at[0] == last for at in narrower), (case, part)
            assert len(wider) == len(narrower), (case, part)                 # the way back undoes the way there
        # Catches: a number that never comes, or that goes with who needs you: how it stands is the width's alone.
        assert len(parts["count"][0]) == 1, case
        assert parts["words"] == [[], []] or need, case
    for zoom in (100, 140):
        assert told[f"12 at {zoom}"]["count"] == told[f"0 at {zoom}"]["count"], zoom
