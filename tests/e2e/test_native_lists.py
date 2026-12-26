"""The bar's lists scrolled by the browser (the person's words:
«it's kinda annoying the lag it insert while scrolling»), on the fake app with the scene `crowd` (eleven
rows; the row `many` lists a folder of 5,000 directories, its Files tree 501 lines) in headless Chrome at 1440×900, the
session list then in a 1440×560 window. With the browser's own wheel, each turn followed in the page until the place is
the same over two frames:
1. one turn of 100 moves the rows by 100 px (what this Chrome scrolls a turn), smoothly, by no row;
2. twenty turns leave the list's height alone, and after each `… n more` counts the rows below its own top;
3. at the end the last row's bottom is on the list's bottom edge (within 1 px) and the hint is hidden; a turn further
   changes nothing; a turn back moves 100 px and brings the hint back;
4. ↑ to a row above the view and ↓ to a row under the hint bring it wholly into the rows' room;
5. a push that changes nothing keeps the place for a second; a Files tree drawn anew (every line a new element) keeps
   the place and its first row in view.
Where the rows do not move under the browser's wheel (a script hiding whole rows a notch: `scrollTop`
stays 0), 1, 2, 3 and 5 fail; 4 is a guard. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_native_lists.py [--shots DIR]
"""
import asyncio                                                               # pauses between samples
import json                                                                  # values written into page scripts
import signal                                                                # the fake app's end
from pathlib import Path                                                     # the evidence's folder

import pytest                                                                # the `browser` marker

from tests.e2e.native_page import FILES, IN_ROOM, SESSIONS, read, turn       # a list as seen; the wheel
from tests.e2e.pair_rig import unfolded                                      # the manager unfolded
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.test_crowd import crowd_app                                   # the scene `crowd`
from tests.e2e.test_list_end import PUSHES                                   # the pushes, counted in the page
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
MANY = f"{0xc0 + 8:08x}"                                                     # the row on the folder of 5,000 directories
TURN = 100                                                                   # px a turn of 100 scrolls
COMMAND = ("fetch('command', {{method: 'POST', headers: {{'Content-Type': 'application/json'}}, "
           "body: JSON.stringify({{name: {!r}, args: {}}})}}).then((r) => r.json())")  # what a click would send
KEYS = "window.__ade.state().rows.map((r) => r.key)"                         # the rows' keys, in the list's order
FIRST_PATH = ("(() => { const b = document.querySelector('#files .tree > .list-body'), t = b.getBoundingClientRect().top;"
              " const r = [...b.children].find((e) => e.getBoundingClientRect().bottom > t + 0.5);"
              " return [r.dataset.path, Math.round((r.getBoundingClientRect().top - t) * 10) / 10]; })()")


async def walk(page, sel: str, turns: int) -> dict:
    """One turn, `turns` more, a turn to the end, one past it and one back: the list after each."""
    seen = {"before": await read(page, sel)}                                 # nothing scrolled
    seen["turns"] = [await turn(page, sel, TURN) for _ in range(turns + 1)]  # the first, then the others
    seen["end"] = await turn(page, sel, 100000)                              # the browser's own wheel, to the end
    seen["past"] = await turn(page, sel, TURN)                               # one more: nothing moves
    seen["back"] = await turn(page, sel, -TURN)                              # one back
    return seen                                                              # for the assertions


def judge(case: str, w: dict) -> list:
    """The must-be-trues of one walk, each failure named with its case."""
    fail, b, turns = [], w["before"], w["turns"]                             # what failed; the top; each turn
    tops = [b["top"], *[t["top"] for t in turns]]                            # the place after each turn
    # Catches: a list the browser's wheel does not scroll, or one that snaps to rows.
    if b["top"] != 0 or abs(tops[1] - TURN) > 0.5:
        fail.append(f"{case}: one turn moved the rows from {tops[0]} to {tops[1]}, not by {TURN} px")
    # Catches: a turn that moves by another distance before the end (a row's height, a notch's own rule).
    steps = [round(y - x, 1) for x, y in zip(tops, tops[1:])]                # each turn's move
    moving = steps[:steps.index(0)] if 0 in steps else steps                 # the turns before the end
    if not moving or any(abs(m - TURN) > 0.5 for m in moving[:-1]) or not 0 < moving[-1] <= TURN + 0.5 \
            or any(steps[len(moving):]):
        fail.append(f"{case}: turns moved by {steps}")
    for n, s in enumerate([b, *turns, w["end"], w["past"], w["back"]]):      # every place read
        # Catches: the hint growing or shrinking the list (it is drawn over the last line).
        if s["h"] != b["h"]:
            fail.append(f"{case}: read {n}: the list is {s['h']} px high, not {b['h']}")
        # Catches: a count that is not the rows below the hint's top, or no hint while a row is cut below the edge.
        if (s["hint"] is None and s["cut"]) or (s["hint"] is not None and s["hint"] != f"… {s['below']} more"):
            fail.append(f"{case}: read {n}: hint {s['hint']!r}, {s['below']} below its top, {s['cut']} cut")
    end = w["end"]                                                           # the end
    # Catches (the «ghost session»): room under the last row at the end, or a hint left there.
    if end["hint"] is not None or abs(end["gap"]) > 1 or end["top"] < max(tops):
        fail.append(f"{case}: at the end hint {end['hint']!r}, {end['gap']} px under the last row, at {end['top']}")
    if w["past"]["top"] != end["top"]:                                       # nothing below the end
        fail.append(f"{case}: a turn past the end moved {end['top']} → {w['past']['top']}")
    back = w["back"]                                                         # a turn back from the end
    if abs(end["top"] - back["top"] - TURN) > 0.5 or not back["hint"]:      # the hint is back with its count
        fail.append(f"{case}: a turn back from {end['top']} to {back['top']}, hint {back['hint']!r}")
    return fail                                                              # empty when it holds


async def walks(person) -> dict:
    """The Files tree of 501 lines at 1440×900, then the session list in a 1440×560 window."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager at 1440×900
    await page.eval(COMMAND.format("select", f'{{session: "{MANY}", now: true}}'))  # a click's command
    await until(page, f"document.querySelectorAll('{FILES} > .list-body > *').length === 501", 30)
    await person.front()                                                     # in front: frames run
    seen["tree"] = await walk(page, FILES, 20)                               # twenty turns, then the end
    await page.viewport(1440, 560)                                           # a short window
    await read(page, SESSIONS)                                               # laid out
    seen["sessions"] = await walk(page, SESSIONS, 20)                        # to the end within twenty
    await person.shot("native-lists-walked")
    return seen                                                              # for the assertions


async def reveals(person) -> dict:
    """In the 1440×560 window: at the end, ↑ onto the row above the view; at the top, ↓ onto the row under the hint."""
    page, seen = person.page, {}                                             # the page; what was found
    end = await turn(page, SESSIONS, 100000)                                 # the end
    keys = await page.eval(KEYS)                                             # the rows, in order
    first = keys.index(end["whole"][0])                                      # the first row wholly in view
    seen["above"] = end["top"] > 0 and first > 0                             # a row above it, not wholly in view
    await page.eval(COMMAND.format("select", f'{{session: "{keys[first]}"}}'))  # selected where it is
    await until(page, f"window.__ade.state().view.selected === {keys[first]!r}")
    await page.eval("document.getElementById('sessions').focus()")           # the keys in the list
    await person.key("ArrowUp")                                              # the selection to the row above
    await until(page, f"window.__ade.state().view.selected === {keys[first - 1]!r}")
    seen["up"] = await placed(page, keys[first - 1])                         # where it came
    top = await turn(page, SESSIONS, -100000)                                # the top
    last = keys.index(top["whole"][-1])                                      # the last row wholly in the rows' room
    await page.eval(COMMAND.format("select", f'{{session: "{keys[last]}"}}'))  # selected where it is
    await until(page, f"window.__ade.state().view.selected === {keys[last]!r}")
    seen["under"] = top["hint"]                                              # the hint shown, a row under it
    await page.eval("document.getElementById('sessions').focus()")           # the keys in the list
    await person.key("ArrowDown")                                            # the selection to the row under the hint
    await until(page, f"window.__ade.state().view.selected === {keys[last + 1]!r}")
    seen["down"] = await placed(page, keys[last + 1])                        # where it came
    return seen                                                              # for the assertions


async def placed(page, key: str) -> dict:
    """The row `key` against the rows' room once the list settled: in or not; its top's distance below the list's top
    edge, its bottom's above the room's bottom edge (the hint's top while shown)."""
    s = await read(page, SESSIONS)                                           # settled
    where = await page.eval(f"{IN_ROOM}({json.dumps(SESSIONS)}, {json.dumps(key)})")  # in the rows' room
    box = await page.eval(f"""(() => {{ const b = document.querySelector('{SESSIONS} > .list-body').getBoundingClientRect();
      const r = document.querySelector('#sessions .row[data-key="{key}"]').getBoundingClientRect();
      return [Math.round((r.top - b.top) * 10) / 10, Math.round(({s["edge"]} - r.bottom) * 10) / 10]; }})()""")
    return {"where": where, "top": box[0], "bottom": box[1], "hint": s["hint"]}  # its gaps to the room's edges


async def pushes(person) -> dict:
    """The session list one turn from its top, then two pushes; the Files tree ten turns down, then drawn anew."""
    page, seen = person.page, {}                                             # the page; what was found
    await page.viewport(1440, 876)                                           # the session list overflows here too, by
                                                                             # more than one turn
    await turn(page, SESSIONS, -100000)                                      # its top
    place = (await turn(page, SESSIONS, TURN))["top"]                        # one turn down
    n = (await page.eval(PUSHES))["n"]                                       # pushes so far
    await page.eval(COMMAND.format("edge-peek", "{value: 'off'}"))           # a push that draws nothing in the bar
    await until(page, f"window.__pushes.n > {n}")                            # it came
    seen["sessions"] = [place]                                               # before, then five reads over a second
    for _ in range(5):
        seen["sessions"].append((await read(page, SESSIONS))["top"]); await asyncio.sleep(0.2)
    await page.eval(COMMAND.format("edge-peek", "{value: 'on'}"))            # back
    await page.eval(COMMAND.format("select", f'{{session: "{MANY}", now: true}}'))  # the long tree again
    await until(page, f"document.querySelectorAll('{FILES} > .list-body > *').length === 501", 30)
    await turn(page, FILES, -100000)                                         # its top
    for _ in range(10):                                                      # ten turns down the tree
        await turn(page, FILES, TURN)
    seen["tree"] = [(await read(page, FILES))["top"], await page.eval(FIRST_PATH)]  # its place, its first row
    for _ in range(2):                                                       # the tree drawn anew, twice
        shown = await page.eval("window.__ade.state().view.branch_shown")
        await page.eval(COMMAND.format("toggle-branch", "{}"))
        await until(page, f"window.__ade.state().view.branch_shown === {json.dumps(not shown)}")
    seen["tree"] += [(await read(page, FILES))["top"], await page.eval(FIRST_PATH)]  # after
    return seen                                                              # for the assertions


def run(tmp_path, request, checks) -> dict:
    """The fake app with the scene `crowd` and one page; `checks(person)` in it; both ended after."""
    shots = request.config.getoption("--shots")                              # a person's folder, or the test's
    evidence = Path(shots).resolve() if shots else tmp_path / "evidence"     # where the screenshots land

    async def body():
        app, url = await crowd_app()                                         # the scene
        person = AutoPerson(url, evidence, tmp_path / "chrome-profile")      # headless, its own profile
        try:
            await person.start()                                             # Chrome, then the page on the code
            assert await person.wait_ready()                                 # the first state drawn
            await until(person.page, "window.__ade.state().rows.length === 11", 20)  # the list read
            await person.page.eval(PUSHES)                                   # pushes counted from now
            return await checks(person)                                      # the checks
        finally:
            await person.stop()                                              # Chrome ends
            app.send_signal(signal.SIGTERM)                                  # the fake app ends, by its own pid
            assert await asyncio.wait_for(app.wait(), 15) == 0               # cleanly
    return asyncio.run(body())                                               # one run


def test_the_bar_lists_scroll_by_the_browser_and_say_what_is_below(tmp_path, request):
    """The Files tree of 501 lines and the session list: the browser's distance, the hint's count, a tight end."""
    seen = run(tmp_path, request, walks)                                     # one run
    fail = judge("files tree 1440x900", seen["tree"]) + judge("sessions 1440x560", seen["sessions"])
    assert fail == [], "\n".join(fail)                                       # every case, every must-be-true, named


def test_a_moved_selection_comes_into_view_and_a_push_keeps_the_place(tmp_path, request):
    """↑ above the view and ↓ under the hint bring the row into the rows' room; pushes keep the place."""
    async def checks(person):
        seen = {}                                                            # what was found
        await walks(person)                                                  # the window as the walks leave it
        seen.update(await reveals(person))                                   # ↑ and ↓
        seen.update(await pushes(person))                                    # the place across pushes
        return seen
    seen = run(tmp_path, request, checks)                                    # one run
    # Guards: ↑ onto a row above the view: its top on the top edge; ↓ onto a row under the hint: wholly above it.
    assert seen["above"] is True and seen["up"]["where"] == "in" and abs(seen["up"]["top"]) <= 1, seen
    assert seen["under"] and seen["down"]["where"] == "in", seen
    assert abs(seen["down"]["bottom"]) <= 1 or seen["down"]["hint"] is None, seen  # on the hint's top, or the end
    # Catches: a push that moves a scrolled list; a tree drawn anew that loses its place.
    assert seen["sessions"][0] == TURN and set(seen["sessions"]) == {TURN}, seen["sessions"]
    assert seen["tree"][0] == 10 * TURN and seen["tree"][0:2] == seen["tree"][2:4], seen["tree"]
