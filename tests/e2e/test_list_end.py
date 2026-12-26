"""The end of a list (in the person's words: «when scrolling
down the session until no more "x more" shows, it scrolls down further like there is a "ghost" session that leave
some space between the real last session and the below separator line»), the bar's lists
scrolled by the browser (the rows move by the browser's distance, the
hint is drawn over the last line). On the fake app with the scene `whole` in headless Chrome, turns of the browser's
own wheel over the session list, Files (its folders opened until it overflows), in low windows, 1440
and 1280 wide, and over the session list with Files collapsed in a 1440×480 window. For each list:
1. settled: after each turn, five samples over half a second read the same state, and `… n more` is shown exactly
   while a row's bottom is below the list's bottom edge, with the count of the rows whose bottom is below its top;
2. tight at the end: the hint hidden, the last row's bottom within 1 px of the list's bottom edge; one more turn
   changes nothing;
3. one turn, 100 px on the way down (the last one may move less); a turn up from the end moves 100 px and brings the
   hint back with its count;
4. back at the top, every row's box where it was before any scroll.
The cases are those of before, with the hints at the top and the ends the balanced bar gives (each section the room
its rows need while that fits an equal share, the person's word); «one notch, one row» became «one turn, the
browser's 100 px», and the end's first row the browser's own place (`end_top`: the rows' height less the list's, the
list now the room the hint's line was beside). A list the balance gives all it needs (the eight sessions in a
high window) is judged whole: no hint, no turn moves it. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_list_end.py [--shots DIR]
"""
import asyncio                                                               # pauses between samples
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.native_page import CENTRE, FILES, READ, SESSIONS, read          # the bar's lists, natively
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE = "0000000d"                                                           # row 3 of the scene (its tree, its pages)
LIMIT = 30                                                                   # turns before a walk gives up
TURN = 100                                                                   # px a turn of 100 scrolls
COMMAND = ("fetch('command', {{method: 'POST', headers: {{'Content-Type': 'application/json'}}, "
           "body: JSON.stringify({{name: {!r}, args: {}}})}}).then((r) => r.json())")  # what a click would send
FRAMES = "new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r(1))))"  # laid out, drawn
STATE = READ                                                                 # what the person sees of one list
PUSHES = ("(() => { if (!window.__pushes) { let last = window.__ade.state(); window.__pushes = { n: 0, at: Date.now() };"
          " setInterval(() => { const now = window.__ade.state(); if (now !== last) { last = now;"
          " window.__pushes.n++; window.__pushes.at = Date.now(); } }, 10); } return window.__pushes; })()")  # counted


def sig(state: dict) -> tuple:
    """What «the same state» means: the hint's text, the place, the last row's gap to the bottom edge."""
    return state["hint"], state["top"], state["gap"]                         # three values


async def look(page, sel: str) -> dict:
    """One list as drawn now, once its place is the same over two frames."""
    return await read(page, sel)                                             # settled in the page, then read


async def samples(page, sel: str) -> list:
    """Five reads of one list over half a second, the first once it is settled."""
    out = [await read(page, sel)]                                            # settled
    for _ in range(4):                                                       # over half a second
        await asyncio.sleep(0.1)                                             # a pause
        out.append(await page.eval(f"{STATE}({json.dumps(sel)})"))           # now
    return out                                                               # in order


async def quiet(page) -> int:
    """Wait until no state was pushed for 2 s (a push redraws the session list), and say how many came so far."""
    for _ in range(60):                                                      # at most 30 s
        seen = await page.eval(PUSHES)                                       # the counter
        if await page.eval("Date.now()") - seen["at"] >= 2000:               # quiet long enough
            return seen["n"]                                                 # pushes so far
        await asyncio.sleep(0.5)                                             # a pause
    raise AssertionError("the scene kept pushing state")                     # never quiet


async def walk(person, sel: str) -> dict:
    """Turn by turn down to the end and one turn more, one turn up, then back to the top."""
    page = person.page                                                       # page 1
    pushed = await quiet(page)                                               # no push redraws the list meanwhile
    before = await look(page, sel)                                           # nothing scrolled
    x, y = await page.eval(f"{CENTRE}({json.dumps(sel)})")                   # over the list
    down = []                                                                # each turn's five samples
    for _ in range(LIMIT):                                                   # until a turn changes nothing
        await page.wheel(x, y, TURN)                                         # one turn down
        down.append(await samples(page, sel))                                # what it settled to
        if len(down) > 1 and sig(down[-1][-1]) == sig(down[-2][-1]):         # the end, and one turn more
            break                                                            # done
    await page.wheel(x, y, -TURN)                                            # one turn up from the end
    up = await samples(page, sel)                                            # what it settled to
    back = await look(page, sel)                                             # then back to the top
    for _ in range(LIMIT):                                                   # until a turn changes nothing
        await page.wheel(x, y, -TURN)                                        # one turn up
        now = await look(page, sel)                                          # settled
        if sig(now) == sig(back):                                            # the top
            break                                                            # done
        back = now                                                           # one more
    pushes = (await page.eval(PUSHES))["n"] - pushed                         # pushes during the walk
    return {"before": before, "down": down, "up": up, "back": back, "pushes": pushes}


def judge(case: str, w: dict, top_hint: str, end_top: "float | None" = None) -> list:
    """The four must-be-trues for one walk; each failure named with its case."""
    fail, down = [], w["down"]                                               # what failed; the turns
    # The case scrolls: the list overflows at the top as written (the scene's rows, this window).
    if w["before"]["hint"] != top_hint or w["before"]["top"] != 0:
        fail.append(f"{case}: at the top {w['before']['hint']!r}, at {w['before']['top']}")
    fail += settled(case, w)                                                 # 1
    fail += end_checks(case, w, end_top)                                     # 2 and 3
    # Catches: a top that moved after a scroll (the hint's room or the section's size not given back).
    if w["back"]["boxes"] != w["before"]["boxes"] or w["back"]["hint"] != w["before"]["hint"]:
        fail.append(f"{case}: back at the top {sig(w['back'])} is not {sig(w['before'])}")
    return fail                                                              # empty when it holds


def settled(case: str, w: dict) -> list:
    """1: no push during the walk; each turn settled; the hint exactly while a row is below the bottom edge."""
    fail = []                                                                # what failed
    # Catches: a push that redrew the list during the walk (the test's own precondition, not the page's defect).
    if w["pushes"]:
        fail.append(f"{case}: {w['pushes']} state pushes arrived during the walk")
    for n, five in enumerate([*w["down"], w["up"]], 1):                      # each turn's five samples
        # Catches: a turn whose state keeps moving (the layout changing after it).
        if len({sig(s) for s in five}) != 1:
            fail.append(f"{case}: turn {n} did not settle: {[sig(s) for s in five]}")
        # Catches: the hint and the room feeding each other (a hint with nothing below, a cut row unsaid).
        for s in five:
            if (s["hint"] is None and s["cut"]) or (s["hint"] is not None and s["hint"] != f"… {s['below']} more"):
                fail.append(f"{case}: turn {n}: hint {s['hint']!r} with {s['below']} below its top, {s['cut']} cut")
    return fail                                                              # empty when it holds


def end_checks(case: str, w: dict, end_top: "float | None") -> list:
    """2 and 3: the end, one turn past it, the turns before it, one turn up from it."""
    fail, down = [], w["down"]                                               # what failed; the turns
    if len(down) < 2 or sig(down[-1][-1]) != sig(down[-2][-1]):              # never stopped
        return [f"{case}: no end within {LIMIT} turns"]                      # nothing more to judge
    end, tops = down[-2][-1], [w["before"]["top"], *[five[-1]["top"] for five in down[:-1]]]  # the end; each place
    # Catches: the «ghost» row, a blank under the last row; or a hint left at the end.
    if end["hint"] is not None or abs(end["gap"]) > 1:
        fail.append(f"{case}: at the end hint {end['hint']!r}, {end['gap']} px under the last row")
    # The end of this window, written out (the rows' height less the list's).
    if end_top is not None and abs(end["top"] - end_top) > 1:
        fail.append(f"{case}: the end is at {end['top']}, not {end_top}")
    # Catches: a turn that moves more or less than the browser's 100 px on the way down (the last one may move less).
    steps = [round(b - a, 1) for a, b in zip(tops, tops[1:])]                # each turn's move
    if any(abs(s - TURN) > 0.5 for s in steps[:-1]) or not 0 < steps[-1] <= TURN + 0.5:
        fail.append(f"{case}: the turns moved by {steps}")
    up = w["up"][-1]                                                         # one turn up from the end
    # Catches: no hint back after the turn up, a wrong count, or a turn up of another distance.
    if not up["below"] or up["hint"] != f"… {up['below']} more" or abs(end["top"] - up["top"] - min(TURN, end["top"])) > 0.5:
        fail.append(f"{case}: a turn up from the end: hint {up['hint']!r}, at {up['top']} from {end['top']}")
    return fail                                                              # empty when it holds


def whole(case: str, w: dict) -> list:
    """A list shown whole: no hint at the top, settled, no turn moves it or brings a hint, its last row on its bottom
    edge, back where it was; each failure named with its case."""
    fail, five = [], [*w["down"], w["up"]]                                   # what failed; each turn's samples
    # Catches: a list the balance should show whole that is cut (a hint, a row below the edge) or scrolls.
    if w["before"]["hint"] is not None or w["before"]["cut"] or w["before"]["top"] != 0:
        fail.append(f"{case}: at the top {w['before']['hint']!r}, {w['before']['cut']} cut, at {w['before']['top']}")
    fail += settled(case, w)                                                 # 1, as for a list that scrolls
    # Catches: a turn that moves a whole list, or a hint drawn with nothing below it.
    if any(s[-1]["top"] != 0 or s[-1]["hint"] is not None for s in five):
        fail.append(f"{case}: a whole list moved or said more: {[sig(s[-1]) for s in five]}")
    # Catches: a list that ends loose: blank under its last row (its section given more than its rows).
    if abs(w["before"]["gap"]) > 1:
        fail.append(f"{case}: {w['before']['gap']} px under the last row")
    # Catches: rows that are not back where they were.
    if w["back"]["boxes"] != w["before"]["boxes"]:
        fail.append(f"{case}: back at the top {sig(w['back'])} is not {sig(w['before'])}")
    return fail                                                              # empty when it holds


async def every_folder_open(person) -> None:
    """Open Files' folders, one at a time, until none is left folded (the scene's tree then has 13 lines)."""
    page = person.page                                                       # page 1
    for _ in range(8):                                                       # the scene has four folders to open
        rows = await page.eval(f"{STATE}({json.dumps(FILES)}).rows")         # lines now
        clicked = await page.eval("(() => { const d = [...document.querySelectorAll('#files .tree-line.dir')]"
                                  ".find((e) => !!e.querySelector('.chev svg[data-icon=\"chevron-right\"]')); if (d) d.click();"
                                  " return !!d; })()")                       # a folded folder opened
        if not clicked:                                                      # none left
            return                                                           # done
        await until(page, f"{STATE}({json.dumps(FILES)}).rows > {rows}")     # listed, pushed, drawn
    raise AssertionError("folders kept opening")                             # the scene changed


async def window(person, width: int, height: int) -> None:
    """The window at another size, laid out."""
    await person.page.viewport(width, height)                                # the page's window
    await person.page.eval(FRAMES)                                           # laid out
    await asyncio.sleep(0.3)                                                 # the observers ran


async def walks_1440(person, app) -> dict:
    """1440×900: the session list, all it needs; 1440×640: the session list as the remark found it, then Files with
    every folder opened, both cut; then the session list with Files collapsed in a 1440×480 window."""
    page, seen = person.page, {}                                             # the page; the walks
    await unfolded(person, GUIDE)                                            # the drawn window's size, the guide selected
    await until(page, "!!document.querySelector('#files .tree-line')")       # its tree
    await person.front()                                                     # in front: frames run
    seen["high"] = await walk(person, SESSIONS)                              # room for each of its rows
    await window(person, 1440, 640); seen[SESSIONS] = await walk(person, SESSIONS)  # the remark's case
    await every_folder_open(person)                                          # Files says `… n more`
    seen[FILES] = await walk(person, FILES)                                  # down, up, back
    await person.shot("list-end-1440")                                       # the window after the walks
    await page.eval(COMMAND.format("collapse", '{section: "files", collapsed: true}'))  # Files folded
    await until(page, "window.__ade.state().view.collapsed.length === 1")    # as pushed
    await window(person, 1440, 480)                                          # another height
    seen["collapsed"] = await walk(person, SESSIONS)                         # the session list alone
    return seen                                                              # for the assertions


async def walks_1280(person, app) -> dict:
    """1280×800: the session list, all it needs; 1280×600: the session list, then Files with every folder opened."""
    page, seen = person.page, {}                                             # the page; the walks
    await unfolded(person, GUIDE)                                            # the guide selected
    await until(page, "!!document.querySelector('#files .tree-line')")       # its tree
    await window(person, 1280, 800)                                          # the smaller window
    await person.front()                                                     # in front: frames run
    seen["high"] = await walk(person, SESSIONS)                              # the session list, whole
    await window(person, 1280, 600); seen[SESSIONS] = await walk(person, SESSIONS)  # and cut
    await every_folder_open(person)                                          # Files says `… n more`
    seen[FILES] = await walk(person, FILES)                                  # down, up, back
    await person.shot("list-end-1280")                                       # the window after the walks
    return seen                                                              # for the assertions


def said(seen: dict) -> None:
    """Print each walked list's height, its hint's top and its hint at the top, before anything is judged."""
    walked = {k: w["before"] for k, w in seen.items() if isinstance(w, dict) and "before" in w}  # the walks
    print(f"before: {json.dumps({k: [b['h'], b['edge'], b['hint']] for k, b in walked.items()}, ensure_ascii=False)}")


def test_every_list_of_the_bar_ends_tight_and_settles_at_1440(tmp_path, request):
    """The session list (the remark's case), Files; the session list at another height."""
    seen = run_pair(tmp_path, request, ("whole",), walks_1440)               # one run
    said(seen)                                                               # each list's height, before judging
    fail = whole("sessions 1440x900", seen["high"])                          # 8 rows of 55 px: all they need
    fail += judge("sessions 1440x640", seen[SESSIONS], "… 3 more", end_top=123)  # 440 px; it ends 8 px over the window's edge
    fail += judge("files 1440x640", seen[FILES], "… 5 more")                 # 13 lines of 24 px
    fail += judge("sessions collapsed 1440x480", seen["collapsed"], "… 4 more", end_top=153)  # 440 px
    assert fail == [], "\n".join(fail)                                       # every case, every must-be-true, named


def test_every_list_of_the_bar_ends_tight_and_settles_at_1280(tmp_path, request):
    """The same two lists in the smaller window the look is also measured at."""
    seen = run_pair(tmp_path, request, ("whole",), walks_1280)               # one run
    said(seen)                                                               # each list's height, before judging
    fail = whole("sessions 1280x800", seen["high"])                          # 8 rows of 55 px: all they need
    fail += judge("sessions 1280x600", seen[SESSIONS], "… 4 more")           # the same
    fail += judge("files 1280x600", seen[FILES], "… 6 more")                 # 13 lines of 24 px
    assert fail == [], "\n".join(fail)                                       # every case, every must-be-true, named
